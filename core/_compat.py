"""Optional-dependency helpers. Core algorithms run on NumPy + Pillow alone; OpenCV/SciPy
are used automatically when installed for speed and extra robustness."""
from __future__ import annotations

import numpy as np

try:  # pragma: no cover - depends on environment
    import cv2  # type: ignore
except Exception:  # noqa: BLE001
    cv2 = None
try:  # pragma: no cover
    from scipy import ndimage as ndi  # type: ignore
except Exception:  # noqa: BLE001
    ndi = None


def label_components(mask: np.ndarray, connectivity: int = 8):
    """Label connected components of a boolean mask.

    Returns (labels, n). Uses OpenCV / SciPy when available, otherwise a run-length
    union-find implementation (exact, O(number of runs)).
    """
    mask = np.ascontiguousarray(mask.astype(bool))
    if cv2 is not None:
        n, lab = cv2.connectedComponents(mask.astype(np.uint8), connectivity=connectivity)
        return lab.astype(np.int32), int(n - 1)
    if ndi is not None:
        st = np.ones((3, 3)) if connectivity == 8 else None
        lab, n = ndi.label(mask, structure=st)
        return lab.astype(np.int32), int(n)
    return _label_runs(mask, connectivity)


def _label_runs(mask: np.ndarray, connectivity: int):
    """Exact run-based connected-component labelling with union-find (pure NumPy/Python)."""
    h, w = mask.shape
    parent: list[int] = []

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    ext = 1 if connectivity == 8 else 0
    pad = np.zeros((h, w + 2), dtype=np.int8)
    pad[:, 1:-1] = mask
    d = np.diff(pad, axis=1)
    prev: list[tuple[int, int, int]] = []
    all_runs: list[tuple[int, int, int, int]] = []
    for y in range(h):
        starts = np.flatnonzero(d[y] == 1)
        ends = np.flatnonzero(d[y] == -1)
        cur = []
        j0 = 0
        for s, e in zip(starts.tolist(), ends.tolist()):
            rid = len(parent)
            parent.append(rid)
            while j0 < len(prev) and prev[j0][1] + ext <= s:
                j0 += 1
            k = j0
            while k < len(prev) and prev[k][0] < e + ext:
                ra, rb = find(rid), find(prev[k][2])
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
                k += 1
            cur.append((s, e, rid))
            all_runs.append((y, s, e, rid))
        prev = cur
    lab = np.zeros((h, w), dtype=np.int32)
    roots: dict[int, int] = {}
    for y, s, e, rid in all_runs:
        r = find(rid)
        if r not in roots:
            roots[r] = len(roots) + 1
        lab[y, s:e] = roots[r]
    return lab, len(roots)


def column_runs(mask: np.ndarray, x: int):
    """Runs (start, end_exclusive) of True pixels in column x."""
    return run_lengths_1d(mask[:, x])


def component_stats(labels: np.ndarray, n: int):
    """Return list of dicts: label, area, bbox (x0,y0,x1,y1 inclusive), centroid."""
    if n == 0:
        return []
    ys, xs = np.nonzero(labels)
    ls = labels[ys, xs]
    area = np.bincount(ls, minlength=n + 1)
    sx = np.bincount(ls, weights=xs, minlength=n + 1)
    sy = np.bincount(ls, weights=ys, minlength=n + 1)
    x0 = np.full(n + 1, 1 << 30); y0 = np.full(n + 1, 1 << 30)
    x1 = np.full(n + 1, -1); y1 = np.full(n + 1, -1)
    np.minimum.at(x0, ls, xs); np.minimum.at(y0, ls, ys)
    np.maximum.at(x1, ls, xs); np.maximum.at(y1, ls, ys)
    out = []
    for i in range(1, n + 1):
        if area[i] == 0:
            continue
        out.append({"label": i, "area": int(area[i]), "bbox": (int(x0[i]), int(y0[i]), int(x1[i]), int(y1[i])),
                    "cx": float(sx[i] / area[i]), "cy": float(sy[i] / area[i])})
    return out


def dilate(mask: np.ndarray, r: int = 1) -> np.ndarray:
    if r <= 0:
        return mask.copy()
    if cv2 is not None:
        k = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
        return cv2.dilate(mask.astype(np.uint8), k).astype(bool)
    out = mask.copy()
    p = np.pad(mask, r)
    h, w = mask.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= p[r + dy:r + dy + h, r + dx:r + dx + w]
    return out


def erode(mask: np.ndarray, r: int = 1) -> np.ndarray:
    return ~dilate(~mask, r)


def opening(mask, r=1):
    return dilate(erode(mask, r), r)


def closing(mask, r=1):
    return erode(dilate(mask, r), r)


def run_lengths_1d(v: np.ndarray):
    """Start/end (exclusive) indices of True runs in a 1D boolean array."""
    p = np.concatenate([[0], v.astype(np.int8), [0]])
    d = np.diff(p)
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def max_run_along(mask: np.ndarray, axis: int) -> np.ndarray:
    """Longest run of True along an axis (axis=1: per row, axis=0: per column)."""
    m = mask if axis == 1 else mask.T
    res = np.zeros(m.shape[0], dtype=int)
    for i in range(m.shape[0]):
        row = m[i]
        if not row.any():
            continue
        s, e = run_lengths_1d(row)
        res[i] = int((e - s).max())
    return res
