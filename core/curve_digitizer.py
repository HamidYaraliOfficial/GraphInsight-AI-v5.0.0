"""Centre-line extraction and adaptive sampling of a single series mask.

trace format: list of [px, py, run_length, flag]
  flag 0 = clean single run, 1 = ambiguous (several runs, tracked choice),
       2 = steep/vertical segment sample, 3 = gap (filled by linear interpolation)
"""
from __future__ import annotations

import numpy as np

from core._compat import component_stats, label_components, run_lengths_1d

CLEAN, AMBIG, STEEP, GAP = 0, 1, 2, 3


def keep_main_components(mask: np.ndarray, min_frac: float = 0.02, min_px: int = 15) -> np.ndarray:
    lab, n = label_components(mask)
    if n == 0:
        return mask
    comps = component_stats(lab, n)
    total = sum(c["area"] for c in comps)
    keep = [c["label"] for c in comps if c["area"] >= max(min_px, min_frac * total)]
    return np.isin(lab, keep)


def trace_centerline(mask: np.ndarray, thickness: float, max_gap: int = 25, x_range=None) -> list:
    """Column-wise tracking of the curve centre. Returns trace list sorted by px."""
    cols = np.flatnonzero(mask.any(axis=0))
    if len(cols) == 0:
        return []
    if x_range:
        cols = cols[(cols >= x_range[0]) & (cols <= x_range[1])]
    t = max(1.0, thickness)
    trace = []
    prev_y, prev_slope = None, 0.0
    last_x = None
    for x in cols:
        s, e = run_lengths_1d(mask[:, x])
        if len(s) == 0:
            continue
        centres = (s + e - 1) / 2.0
        lens = e - s
        if prev_y is None:
            k = int(np.argmax(lens))
            flag = CLEAN if len(s) == 1 else AMBIG
        else:
            pred = prev_y + prev_slope * (x - last_x)
            # distance of prediction to run interval (0 if inside)
            dist = np.maximum(0, np.maximum(s - pred, pred - (e - 1)))
            k = int(np.argmin(dist + 0.05 * np.abs(centres - pred)))
            flag = CLEAN if len(s) == 1 else AMBIG
        if last_x is not None and x - last_x > 1:
            gap = x - last_x
            if gap <= max_gap and trace:
                y_a = trace[-1][1]
                y_b = float(centres[k])
                for gx in range(last_x + 1, x):
                    f = (gx - last_x) / gap
                    trace.append([float(gx), y_a + f * (y_b - y_a), 0.0, GAP])
            else:
                trace.append([float("nan"), float("nan"), 0.0, -1])  # segment break
                prev_y = None
        L = float(lens[k])
        if L > 2.5 * t + 2:
            # steep segment: sample along run in direction of travel
            top, bot = float(s[k]) + t / 2 - 0.5, float(e[k] - 1) - t / 2 + 0.5
            seq = [top, bot]
            if prev_y is not None and abs(prev_y - bot) < abs(prev_y - top):
                seq = [bot, top]
            n_in = max(2, int(L // max(2.0, t)) + 1)
            for yy in np.linspace(seq[0], seq[1], n_in):
                trace.append([float(x), float(yy), L, STEEP])
            new_y = seq[1]
        else:
            new_y = float(centres[k])
            trace.append([float(x), new_y, L, flag])
        if prev_y is not None and last_x is not None:
            sl = (new_y - prev_y) / max(1, x - last_x)
            prev_slope = 0.6 * prev_slope + 0.4 * sl
        prev_y, last_x = new_y, int(x)
    return trace


def split_segments(trace: list) -> list[np.ndarray]:
    segs, cur = [], []
    for r in trace:
        if r[3] == -1:
            if cur:
                segs.append(np.array(cur)); cur = []
        else:
            cur.append(r)
    if cur:
        segs.append(np.array(cur))
    return segs


def rdp(points: np.ndarray, eps: float) -> np.ndarray:
    """Ramer–Douglas–Peucker indices (iterative)."""
    n = len(points)
    if n < 3:
        return np.arange(n)
    keep = np.zeros(n, bool); keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = points[i], points[j]
        seg = b - a
        L = np.hypot(*seg)
        p = points[i + 1:j]
        if L < 1e-12:
            d = np.hypot(*(p - a).T)
        else:
            d = np.abs(seg[0] * (p[:, 1] - a[1]) - seg[1] * (p[:, 0] - a[0])) / L
        k = int(np.argmax(d))
        if d[k] > eps:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return np.flatnonzero(keep)


def sample_trace(trace: list, mode: str = "adaptive", n_points: int = 200, spacing_px: float | None = None,
                 tol_px: float = 0.75, max_spacing_px: float = 25.0) -> list:
    """Return selected trace rows according to sampling mode.
    adaptive: RDP with tolerance + maximum spacing (dense where curvature is high)
    uniform:  ~n_points (or every spacing_px) along arc length
    all:      every traced column"""
    out = []
    for seg in split_segments(trace):
        if len(seg) == 0:
            continue
        xy = seg[:, :2]
        if mode == "all":
            idx = np.arange(len(seg))
        elif mode == "uniform":
            arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
            total = arc[-1]
            if spacing_px:
                step = spacing_px
            else:
                total_all = sum(_arc_len(s) for s in split_segments(trace)) or 1
                step = max(1.0, total_all / max(2, n_points - 1))
            targets = np.arange(0, total + 1e-9, step)
            if total - targets[-1] > step * 0.3:
                targets = np.append(targets, total)
            idx = np.unique(np.searchsorted(arc, targets).clip(0, len(seg) - 1))
        else:
            idx = rdp(xy, tol_px)
            extra = []
            for a, b in zip(idx[:-1], idx[1:]):
                d = np.hypot(*(xy[b] - xy[a]))
                if d > max_spacing_px:
                    k = int(np.ceil(d / max_spacing_px))
                    extra += list(np.linspace(a, b, k + 1).round().astype(int)[1:-1])
            idx = np.unique(np.concatenate([idx, np.array(extra, dtype=int)]))
        out.extend(seg[idx].tolist())
        out.append([np.nan, np.nan, 0, -1])
    return out[:-1] if out else out


def _arc_len(seg):
    return float(np.hypot(*np.diff(seg[:, :2], axis=0).T).sum()) if len(seg) > 1 else 0.0


def detect_markers(mask: np.ndarray, thickness: float, min_size: int = 4) -> list:
    """Markers = compact blobs clearly larger than the stroke thickness.
    A morphological opening (radius ≈ stroke half-width + 1) first strips connecting
    lines, error-bar whiskers and caps so markers attached to them are isolated."""
    from core._compat import opening
    r = max(2, int(max(1.0, thickness) // 2) + 1)
    opened = opening(mask, r)
    if opened.sum() >= min_size * min_size:
        mask = opened
    lab, n = label_components(mask)
    out = []
    t = max(1.0, thickness)
    thr = max(min_size, 2.2 * t)
    for c in component_stats(lab, n):
        x0, y0, x1, y1 = c["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if bw < thr or bh < thr or bw > 12 * t + 20 or bh > 12 * t + 20:
            continue
        ar = bw / bh
        fill = c["area"] / float(bw * bh)
        if 0.5 <= ar <= 2.0 and fill > 0.35:
            conf = round(min(1.0, 0.5 + 0.5 * fill) * (1 - abs(np.log(ar)) / 2), 3)
            out.append([c["cx"], c["cy"], bw, bh, conf])
    # markers sitting on lines: local thickness peaks
    if not out:
        cols = np.flatnonzero(mask.any(axis=0))
        thick = np.zeros(mask.shape[1])
        for x in cols:
            s, e = run_lengths_1d(mask[:, x])
            thick[x] = (e - s).max()
        base = np.median(thick[cols]) if len(cols) else 0
        peak = thick > max(2.2 * base, base + 4)
        s, e = run_lengths_1d(peak)
        for a, b in zip(s, e):
            if b - a >= thr * 0.6 and b - a <= 12 * t + 20:
                xc = (a + b - 1) / 2
                col = mask[:, int(xc)]
                ys = np.flatnonzero(col)
                if len(ys):
                    out.append([float(xc), float(np.median(ys)), int(b - a), int(thick[int(xc)]), 0.6])
    return out


def detect_error_bars(markers: list, mask: np.ndarray, dark: np.ndarray, thickness: float) -> list:
    """For each marker find vertical whiskers (same colour or dark) above/below.
    Returns list of [top_px or None, bottom_px or None, conf] aligned with markers."""
    res = []
    both = mask | dark
    h = mask.shape[0]
    for cx, cy, bw, bh, _ in markers:
        x = int(round(cx))
        cols = [c for c in (x - 1, x, x + 1) if 0 <= c < mask.shape[1]]
        top, bot = None, None
        y_top0, y_bot0 = int(cy - bh / 2) - 1, int(cy + bh / 2) + 1
        for direction in (-1, 1):
            y = y_top0 if direction < 0 else y_bot0
            run = 0
            while 0 <= y < h and any(both[y, c] for c in cols):
                y += direction; run += 1
            if run >= 3:
                if direction < 0:
                    top = float(y + 1)
                else:
                    bot = float(y - 1)
        res.append([top, bot, 0.7 if (top or bot) else 0.0])
    return res
