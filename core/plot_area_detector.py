"""Plot-area, axis-line, grid-line and multi-panel detection."""
from __future__ import annotations

import numpy as np

from core._compat import component_stats, label_components, max_run_along
from core.image_preprocessor import to_gray


def otsu(values: np.ndarray) -> float:
    h, _ = np.histogram(values, bins=256, range=(0, 256))
    p = h / max(1, h.sum())
    w = np.cumsum(p); mu = np.cumsum(p * np.arange(256)); mt = mu[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        sb = (mt * w - mu) ** 2 / (w * (1 - w))
    return float(np.nanargmax(sb))


def dark_mask(rgb: np.ndarray, thr: float | None = None) -> np.ndarray:
    """Dark, low-saturation pixels (axes, text, ticks). Threshold adapts to the image
    (Otsu on low-saturation pixels, clamped to [110, 170]) so blurred/scanned axes survive."""
    g = to_gray(rgb)
    mx = rgb.max(axis=2).astype(int); mn = rgb.min(axis=2).astype(int)
    sat = mx - mn
    if thr is None:
        low = g[sat < 60]
        thr = 110.0
        if low.size and (low < 200).mean() > 0.002:
            thr = float(np.clip(otsu(low[low < 250]) if (low < 250).any() else 110, 110, 170))
    return (g < thr) & (sat < 60)


def _bridge(mask: np.ndarray, axis: int, gap: int = 2) -> np.ndarray:
    """Fill gaps of up to `gap` pixels along an axis (noise-broken lines): a pixel is set
    when set pixels exist within `gap` on both sides along that axis."""
    left = np.zeros_like(mask); right = np.zeros_like(mask)
    for k in range(1, gap + 1):
        if axis == 1:
            left[:, k:] |= mask[:, :-k]; right[:, :-k] |= mask[:, k:]
        else:
            left[k:, :] |= mask[:-k, :]; right[:-k, :] |= mask[k:, :]
    return mask | (left & right)


def _line_candidates(mask: np.ndarray, axis: int, min_frac: float):
    """Rows (axis=1) or columns (axis=0) whose longest dark run >= min_frac of size."""
    runs = max_run_along(_bridge(mask, axis, 2), axis)
    size = mask.shape[1] if axis == 1 else mask.shape[0]
    idx = np.flatnonzero(runs >= min_frac * size)
    groups = []
    for i in idx:
        if groups and i - groups[-1][-1] <= 1:
            groups[-1].append(i)
        else:
            groups.append([i])
    return [(int(round(np.mean(g))), len(g), int(runs[g].max())) for g in groups]


def _run_extent(mask, idx, axis):
    mask = _bridge(mask, axis, 2)
    v = mask[idx] if axis == 1 else mask[:, idx]
    p = np.concatenate([[0], v.astype(np.int8), [0]])
    d = np.diff(p); s = np.flatnonzero(d == 1); e = np.flatnonzero(d == -1)
    k = int(np.argmax(e - s))
    return int(s[k]), int(e[k] - 1)


def detect_plot_area(rgb: np.ndarray) -> dict:
    """Find the plot frame. Strategy: longest horizontal line in the lower part = x-axis,
    longest vertical line in the left part = y-axis; frame top/right if a box exists.
    Returns dict with x0,y0,x1,y1 (pixel bbox of data region), axes lines and confidence."""
    h, w = rgb.shape[:2]
    m = dark_mask(rgb)
    hs = _line_candidates(m, 1, 0.25)
    vs = _line_candidates(m, 0, 0.25)
    res = {"x0": 0, "y0": 0, "x1": w - 1, "y1": h - 1, "confidence": 0.1, "method": "fallback-full-image",
           "x_axis_y": None, "y_axis_x": None, "frame": False, "h_lines": hs, "v_lines": vs}
    if not hs or not vs:
        return res
    # x-axis: the lowest long horizontal line; y-axis: the leftmost long vertical line
    xa = max(hs, key=lambda t: (t[0] > h * 0.4, t[2] * 0.5 + t[0] * 0.5 * (t[2] > 0.5 * max(q[2] for q in hs))))
    ya = min(vs, key=lambda t: (not (t[2] > 0.5 * max(q[2] for q in vs)), t[0]))
    xs0, xs1 = _run_extent(m, xa[0], 1)
    ys0, ys1 = _run_extent(m, ya[0], 0)
    top, right, frame = ys0, xs1, False
    tops = [t for t in hs if t[0] < xa[0] - 0.2 * h and abs(_run_extent(m, t[0], 1)[1] - xs1) < 0.05 * w and t[2] > 0.6 * xa[2]]
    rights = [t for t in vs if t[0] > ya[0] + 0.2 * w and t[2] > 0.6 * ya[2]]
    if tops:
        top = min(tops, key=lambda t: t[0])[0]; frame = True
    if rights:
        right = max(rights, key=lambda t: t[0])[0]; frame = True
    thick_x, thick_y = max(1, xa[1]), max(1, ya[1])
    res.update({
        "x0": int(ya[0] + (thick_y + 1) // 2 + 1), "x1": int(right - (1 if frame else 0)),
        "y0": int(top + (1 if frame else 0)), "y1": int(xa[0] - (thick_x + 1) // 2 - 1),
        "x_axis_y": int(xa[0]), "y_axis_x": int(ya[0]), "x_axis_span": [xs0, xs1], "y_axis_span": [ys0, ys1],
        "axis_thickness": [int(thick_x), int(thick_y)], "frame": frame, "method": "axis-line projection",
    })
    span_ok = (xs1 - xs0) > 0.3 * w and (ys1 - ys0) > 0.3 * h
    corner = abs(xs0 - ya[0]) < 0.04 * w + 3 and abs(ys1 - xa[0]) < 0.04 * h + 3
    res["confidence"] = round(0.45 + 0.3 * span_ok + 0.25 * corner, 2)
    # secondary vertical axis on the right with ticks => possible dual-y
    res["right_axis_x"] = int(right) if rights else None
    return res


def detect_grid_lines(rgb: np.ndarray, area: dict) -> dict:
    """Light gray/thin long lines inside plot area (grid) — positions in full-image pixels."""
    x0, y0, x1, y1 = area["x0"], area["y0"], area["x1"], area["y1"]
    sub = rgb[y0:y1 + 1, x0:x1 + 1].astype(int)
    if sub.size == 0:
        return {"h": [], "v": []}
    g = sub.mean(axis=2); sat = sub.max(axis=2) - sub.min(axis=2)
    gm = (g < 235) & (sat < 30)
    out = {}
    for axis, key, off in ((1, "h", y0), (0, "v", x0)):
        frac = gm.mean(axis=axis)
        idx = np.flatnonzero(frac > 0.5)
        grp = []
        for i in idx:
            if grp and i - grp[-1][-1] <= 1:
                grp[-1].append(i)
            else:
                grp.append([i])
        out[key] = [int(off + round(np.mean(q))) for q in grp]
    return out


def detect_panels(rgb: np.ndarray, min_frac: float = 0.15) -> list[dict]:
    """Detect multiple sub-plots: connected components of long axis-like structures."""
    h, w = rgb.shape[:2]
    m = dark_mask(rgb)
    rh = max_run_along(m, 1)
    lines = np.zeros_like(m)
    # keep only long horizontal + vertical structures
    hrow = np.flatnonzero(rh > min_frac * w)
    for r in hrow:
        lines[r] = m[r]
    rv = max_run_along(m, 0)
    for c in np.flatnonzero(rv > min_frac * h):
        lines[:, c] |= m[:, c]
    lab, n = label_components(lines)
    comps = [c for c in component_stats(lab, n)
             if (c["bbox"][2] - c["bbox"][0]) > min_frac * w and (c["bbox"][3] - c["bbox"][1]) > min_frac * h]
    panels = []
    for c in sorted(comps, key=lambda c: (c["bbox"][1] // max(1, h // 4), c["bbox"][0])):
        x0, y0, x1, y1 = c["bbox"]
        pad_l, pad_b = int(0.12 * (x1 - x0)) + 10, int(0.15 * (y1 - y0)) + 10
        panels.append({"bbox": [max(0, x0 - pad_l), max(0, y0 - 10), min(w - 1, x1 + 10), min(h - 1, y1 + pad_b)],
                       "frame_bbox": [x0, y0, x1, y1]})
    return panels if len(panels) > 1 else [{"bbox": [0, 0, w - 1, h - 1], "frame_bbox": None}]
