"""Curve/series detection by colour segmentation inside the plot area.

Steps
1. Mask out axes/frame, grid lines (low-saturation long straight lines) and text-like
   dark blobs.
2. Quantise colours of remaining foreground pixels, find colour modes (peaks) and merge
   perceptually close ones (CIE-Lab distance) -> one cluster per series colour.
3. Each pixel is assigned to the nearest cluster centre; anti-aliasing halos are kept only
   if close enough in colour.
4. Dark (black/gray) curves are supported as their own cluster once straight structural
   lines and text are removed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from core._compat import component_stats, label_components, max_run_along, opening


@dataclass
class ColorCluster:
    rgb: tuple
    lab: np.ndarray
    count: int
    mask: np.ndarray = field(repr=False, default=None)
    is_dark: bool = False

    @property
    def hex(self):
        return "#%02x%02x%02x" % tuple(int(v) for v in self.rgb)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    a = np.asarray(rgb, dtype=float) / 255.0
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    L = 116 * f[..., 1] - 16
    A = 500 * (f[..., 0] - f[..., 1])
    B = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, A, B], axis=-1)


def structural_mask(rgb: np.ndarray, area: dict, grid: dict | None = None) -> np.ndarray:
    """Pixels belonging to axes, frame, grid and long straight low-saturation lines."""
    h, w = rgb.shape[:2]
    s = np.zeros((h, w), bool)
    a = rgb.astype(int)
    sat = a.max(axis=2) - a.min(axis=2)
    gray = sat < 40
    nonwhite = a.mean(axis=2) < 235
    g = gray & nonwhite
    x0, y0, x1, y1 = area["x0"], area["y0"], area["x1"], area["y1"]
    W_, H_ = x1 - x0 + 1, y1 - y0 + 1
    sub = g[y0:y1 + 1, x0:x1 + 1]
    rh = max_run_along(sub, 1); rv = max_run_along(sub, 0)
    for r in np.flatnonzero(rh > 0.35 * W_):
        s[y0 + r, x0:x1 + 1] |= sub[r]
    for c in np.flatnonzero(rv > 0.35 * H_):
        s[y0:y1 + 1, x0 + c] |= sub[:, c]
    if grid:
        for yy in grid.get("h", []):
            s[max(0, yy - 1):yy + 2, x0:x1 + 1] |= g[max(0, yy - 1):yy + 2, x0:x1 + 1]
        for xx in grid.get("v", []):
            s[y0:y1 + 1, max(0, xx - 1):xx + 2] |= g[y0:y1 + 1, max(0, xx - 1):xx + 2]
    # dilate 1px to catch anti-aliased edges of structural lines
    from core._compat import dilate
    return dilate(s, 1) & g


def text_like_mask(dark: np.ndarray, max_h: int = 25, max_w: int = 40) -> np.ndarray:
    """Small compact dark components (glyphs) — removed from curve candidates."""
    lab, n = label_components(dark)
    out = np.zeros_like(dark)
    for c in component_stats(lab, n):
        x0, y0, x1, y1 = c["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        fill = c["area"] / float(bw * bh)
        if bh <= max_h and bw <= max_w and fill > 0.12 and c["area"] < 400:
            out[lab == c["label"]] = True
    return out


def find_color_clusters(rgb: np.ndarray, area: dict, grid: dict | None = None, min_pixels: int = 40,
                        merge_de: float = 22.0, include_dark: bool = True, max_clusters: int = 12,
                        exclude: np.ndarray | None = None):
    x0, y0, x1, y1 = area["x0"], area["y0"], area["x1"], area["y1"]
    h, w = rgb.shape[:2]
    roi = np.zeros((h, w), bool)
    roi[y0:y1 + 1, x0:x1 + 1] = True
    a = rgb.astype(int)
    sat = a.max(axis=2) - a.min(axis=2)
    mean = a.mean(axis=2)
    struct = structural_mask(rgb, area, grid)
    colored = roi & (sat >= 45) & ~struct
    dark = roi & (sat < 45) & (mean < 110) & ~struct
    if exclude is not None:
        colored &= ~exclude; dark &= ~exclude
    if include_dark and dark.any():
        dark &= ~text_like_mask(dark)
    clusters: list[ColorCluster] = []
    if colored.sum() >= min_pixels:
        px = a[colored]
        # use only well-saturated "core" pixels for modes
        core = px[(px.max(1) - px.min(1)) >= 70]
        if len(core) < min_pixels:
            core = px
        q = core // 16
        keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        cnt = np.bincount(keys, minlength=4096)
        order = np.argsort(cnt)[::-1]
        centres = []
        for k in order[:200]:
            if cnt[k] < max(8, min_pixels // 4):
                break
            sel = core[keys == k]
            c = sel.mean(axis=0)
            lab = rgb_to_lab(c[None])[0]
            merged = False
            for cc in centres:
                if np.linalg.norm(cc["lab"] - lab) < merge_de:
                    tot = cc["n"] + len(sel)
                    cc["rgb"] = (cc["rgb"] * cc["n"] + c * len(sel)) / tot
                    cc["n"] = tot; cc["lab"] = rgb_to_lab(cc["rgb"][None])[0]
                    merged = True; break
            if not merged:
                centres.append({"rgb": c, "lab": lab, "n": len(sel)})
        centres = [c for c in centres if c["n"] >= min_pixels // 2][:max_clusters]
        if centres:
            labs = np.stack([c["lab"] for c in centres])
            plab = rgb_to_lab(px)
            dist = np.linalg.norm(plab[:, None, :] - labs[None, :, :], axis=2)
            # Hue-dominant assignment: anti-aliased pixels lie on the line between centre and white
            nearest = dist.argmin(axis=1)
            dmin = dist.min(axis=1)
            ys, xs = np.nonzero(colored)
            for i, c in enumerate(centres):
                sel = (nearest == i) & (dmin < 55)
                m = np.zeros((h, w), bool)
                m[ys[sel], xs[sel]] = True
                if m.sum() >= min_pixels:
                    # representative colour = mean of the most chromatic 25% pixels (robust to blur/halo)
                    cp = px[sel]
                    chroma = np.hypot(plab[sel][:, 1], plab[sel][:, 2])
                    top = cp[chroma >= np.percentile(chroma, 75)] if len(cp) >= 8 else cp
                    rep = top.mean(axis=0)
                    clusters.append(ColorCluster(rgb=tuple(np.clip(rep, 0, 255).astype(int)), lab=rgb_to_lab(rep[None])[0],
                                                 count=int(m.sum()), mask=m))
    clusters = merge_halo_clusters(clusters)
    clusters = [c for c in clusters if _has_structure(c.mask, min_pixels)]
    if include_dark and dark.sum() >= min_pixels:
        d = opening(dark, 0)
        lab, n = label_components(d)
        keep = np.zeros_like(d)
        for c in component_stats(lab, n):
            bw = c["bbox"][2] - c["bbox"][0] + 1
            bh = c["bbox"][3] - c["bbox"][1] + 1
            if max(bw, bh) >= 25:
                keep[lab == c["label"]] = True
        if keep.sum() >= min_pixels:
            mrgb = a[keep].mean(axis=0)
            clusters.append(ColorCluster(rgb=tuple(mrgb.astype(int)), lab=rgb_to_lab(mrgb[None])[0],
                                         count=int(keep.sum()), mask=keep, is_dark=True))
    clusters.sort(key=lambda c: -c.count)
    return clusters


def _has_structure(mask: np.ndarray, min_pixels: int) -> bool:
    """Reject speckle clusters (JPEG/noise): need one component ≥ max(min_pixels, 25%) of the cluster or ≥ 30 px long."""
    lab, n = label_components(mask)
    if n == 0:
        return False
    comps = component_stats(lab, n)
    big = max(comps, key=lambda c: c["area"])
    ext = max(big["bbox"][2] - big["bbox"][0], big["bbox"][3] - big["bbox"][1])
    return big["area"] >= min_pixels and (ext >= 30 or big["area"] >= 0.25 * mask.sum())


def merge_halo_clusters(clusters: list, adj_frac: float = 0.85, cos_min: float = 0.97) -> list:
    """Merge anti-aliasing halos into their core colour.

    A halo cluster is lighter than a core cluster, has (almost) the same chromatic
    direction relative to white (colour = white + a*(core - white)), and nearly all of
    its pixels touch the core cluster. Genuine distinct series fail the adjacency test."""
    from core._compat import dilate
    clusters = sorted(clusters, key=lambda c: -c.count)
    alive = [True] * len(clusters)
    for j in range(len(clusters)):
        cj = clusters[j]
        dj = 255.0 - np.array(cj.rgb, float)
        for i in range(len(clusters)):
            if i == j or not alive[i] or not alive[j]:
                continue
            ci = clusters[i]
            di = 255.0 - np.array(ci.rgb, float)
            if np.linalg.norm(dj) >= np.linalg.norm(di):
                continue  # j must be lighter
            cos = float(di @ dj / (np.linalg.norm(di) * np.linalg.norm(dj) + 1e-9))
            if cos < cos_min:
                continue
            near = dilate(ci.mask, 2)
            frac = float((cj.mask & near).sum()) / max(1, cj.count)
            if frac >= adj_frac:
                ci.mask = ci.mask | cj.mask
                ci.count = int(ci.mask.sum())
                alive[j] = False
                break
    return [c for c, a in zip(clusters, alive) if a]


def mask_for_color(rgb: np.ndarray, area: dict, color_rgb, tol_de: float = 30.0, grid=None) -> np.ndarray:
    """Manual colour pick: pixels within tol (Lab ΔE) of a chosen colour in plot area."""
    x0, y0, x1, y1 = area["x0"], area["y0"], area["x1"], area["y1"]
    h, w = rgb.shape[:2]
    m = np.zeros((h, w), bool)
    sub = rgb[y0:y1 + 1, x0:x1 + 1]
    d = np.linalg.norm(rgb_to_lab(sub) - rgb_to_lab(np.array(color_rgb, float)[None])[0], axis=2)
    m[y0:y1 + 1, x0:x1 + 1] = d < tol_de
    return m & ~structural_mask(rgb, area, grid)


def line_thickness(mask: np.ndarray) -> float:
    """Median vertical run length of the mask in columns (≈ stroke thickness for flat parts)."""
    lens = []
    cols = np.flatnonzero(mask.any(axis=0))
    step = max(1, len(cols) // 400)
    for x in cols[::step]:
        v = mask[:, x]
        p = np.concatenate([[0], v.astype(np.int8), [0]]); d = np.diff(p)
        s = np.flatnonzero(d == 1); e = np.flatnonzero(d == -1)
        lens.extend((e - s).tolist())
    return float(np.median(lens)) if lens else 0.0
