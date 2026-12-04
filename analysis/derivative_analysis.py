"""Numerical derivatives (finite differences on non-uniform grids, optional smoothing),
slopes, inflection points, curvature, monotonicity and convexity."""
from __future__ import annotations

import numpy as np


def smooth(y, window: int = 5):
    if window <= 1 or len(y) < window:
        return y.copy()
    k = np.ones(window) / window
    pad = window // 2
    yp = np.pad(y, pad, mode="edge")
    return np.convolve(yp, k, mode="valid")[:len(y)]


def resample_uniform(x, y, n: int | None = None):
    n = n or min(max(50, len(x)), 1000)
    xu = np.linspace(x.min(), x.max(), n)
    return xu, np.interp(xu, x, y)


def local_poly_derivative(x, y, half: int = 7, deg: int = 2):
    """Savitzky–Golay-type derivative: local polynomial fit in a sliding window."""
    n = len(x); d1 = np.empty(n); d2 = np.empty(n); ys = np.empty(n)
    for i in range(n):
        lo, hi = max(0, i - half), min(n, i + half + 1)
        c = np.polyfit(x[lo:hi] - x[i], y[lo:hi], min(deg, hi - lo - 1))
        c = np.concatenate([np.zeros(3 - len(c)), c]) if len(c) < 3 else c[-3:]
        ys[i], d1[i], d2[i] = c[-1], c[-2], 2 * c[-3]
    return ys, d1, d2


DERIV_METHODS = {"central": "تفاضل مرکزی + میانگین متحرک", "savgol": "چندجملهای محلی (Savitzky–Golay)",
                 "spline": "مشتق Spline"}


def derivatives(x, y, smooth_window: int = 5, method: str = "central") -> dict:
    """First and second derivative using 2nd-order central differences (np.gradient
    handles non-uniform spacing). Data is resampled on a uniform grid and lightly smoothed
    because differentiation amplifies digitisation noise."""
    if len(x) < 5:
        return {"error": "Need ≥5 points for derivatives"}
    xu, yu = resample_uniform(x, y)
    if method == "savgol":
        ys, d1, d2 = local_poly_derivative(xu, yu, max(3, smooth_window + 2), 2)
    elif method == "spline":
        from analysis.curve_fitting import natural_cubic_spline
        knots = np.linspace(xu.min(), xu.max(), min(40, max(6, len(x) // 4)))
        ky = np.interp(knots, xu, smooth(yu, smooth_window))
        ys = natural_cubic_spline(knots, ky, xu)
        d1 = np.gradient(ys, xu, edge_order=2); d2 = np.gradient(d1, xu, edge_order=2)
    else:
        ys = smooth(yu, smooth_window)
        d1 = np.gradient(ys, xu, edge_order=2)
        d2 = np.gradient(smooth(d1, smooth_window), xu, edge_order=2)
    curv = np.abs(d2) / (1 + d1 ** 2) ** 1.5
    i_max, i_min = int(np.argmax(d1)), int(np.argmin(d1))
    # inflection: sign change in d2 where |d2| crosses with meaningful magnitude
    thr = 0.05 * np.max(np.abs(d2)) if np.any(d2) else 0
    s = np.sign(np.where(np.abs(d2) < thr, 0, d2))
    infl = []
    last = 0; last_i = None
    for i, v in enumerate(s):
        if v == 0:
            continue
        if last != 0 and v != last:
            j = (last_i + i) // 2
            infl.append({"x": float(xu[j]), "y": float(yu[j]), "slope": float(d1[j])})
        last, last_i = v, i
    mono = "increasing" if np.all(d1 >= -1e-12 * np.abs(d1).max()) else \
        "decreasing" if np.all(d1 <= 1e-12 * np.abs(d1).max()) else "non-monotonic"
    frac_convex = float(np.mean(d2 > thr)); frac_concave = float(np.mean(d2 < -thr))
    return {
        "method": f"[{method}] " + f"Central finite differences (2nd order) on uniform resampling (n={len(xu)}), moving-average smoothing w={smooth_window}",
        "x": xu.tolist(), "dy_dx": d1.tolist(), "d2y_dx2": d2.tolist(), "curvature": curv.tolist(),
        "max_slope": {"x": float(xu[i_max]), "value": float(d1[i_max])},
        "min_slope": {"x": float(xu[i_min]), "value": float(d1[i_min])},
        "mean_rate_of_change": float((y[-1] - y[0]) / (x[-1] - x[0])) if x[-1] != x[0] else None,
        "initial_slope": float(np.polyfit(xu[:max(5, len(xu) // 20)], yu[:max(5, len(xu) // 20)], 1)[0]),
        "inflection_points": infl[:20], "monotonicity": mono,
        "convex_fraction": frac_convex, "concave_fraction": frac_concave,
        "limitations": "Derivatives of digitised data are sensitive to pixel noise; second derivatives and "
                       "inflection points are indicative only.",
    }


def slope_segments(x, y, n_seg: int = 5):
    edges = np.linspace(x.min(), x.max(), n_seg + 1)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (x >= a) & (x <= b)
        if m.sum() >= 3:
            k, c = np.polyfit(x[m], y[m], 1)
            out.append({"x_from": float(a), "x_to": float(b), "slope": float(k)})
    return out
