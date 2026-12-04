"""Prepare series data for analysis: sort, de-duplicate x, drop invalid / out-of-area
points, optional outlier flagging (Hampel filter)."""
from __future__ import annotations

import numpy as np


def series_arrays(series, include_interpolated: bool = True, only_valid: bool = True):
    pts = [p for p in series.points if p.x is not None and p.y is not None]
    if not include_interpolated:
        pts = [p for p in pts if p.status != "interpolated"]
    x = np.array([p.x for p in pts], float)
    y = np.array([p.y for p in pts], float)
    ok = np.isfinite(x) & np.isfinite(y)
    return x[ok], y[ok]


def is_function_of_x(x, y, tol_frac: float = 0.02) -> bool:
    """True if the curve is (approximately) single-valued in x."""
    if len(x) < 3:
        return True
    o = np.argsort(x, kind="stable")
    dx = np.diff(x[o])
    return float(np.mean(dx < 0)) < tol_frac


def aggregate_duplicates(x, y):
    """Sort by x and average y for identical x (vertical segments collapse to mean)."""
    o = np.argsort(x, kind="stable")
    x, y = x[o], y[o]
    ux, inv = np.unique(x, return_inverse=True)
    uy = np.bincount(inv, weights=y) / np.bincount(inv)
    return ux, uy


def hampel(y, k: int = 7, t: float = 3.0):
    """Indices flagged as outliers by a Hampel filter (median ± t·1.4826·MAD)."""
    n = len(y)
    flags = np.zeros(n, bool)
    for i in range(n):
        lo, hi = max(0, i - k), min(n, i + k + 1)
        w = y[lo:hi]
        med = np.median(w)
        mad = 1.4826 * np.median(np.abs(w - med))
        if mad > 0 and abs(y[i] - med) > t * mad:
            flags[i] = True
    return flags


def clean_xy(series, include_interpolated=True):
    x, y = series_arrays(series, include_interpolated)
    single = is_function_of_x(x, y)
    xs, ys = aggregate_duplicates(x, y)
    return {"x_raw": x, "y_raw": y, "x": xs, "y": ys, "single_valued": single,
            "outliers": hampel(ys) if len(ys) > 15 else np.zeros(len(ys), bool)}
