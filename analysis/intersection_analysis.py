"""Curve intersections, zero crossings, extrema and plateaus."""
from __future__ import annotations

import numpy as np


def intersections(x1, y1, x2, y2, n: int = 2000) -> list:
    a, b = max(x1.min(), x2.min()), min(x1.max(), x2.max())
    if b <= a:
        return []
    xu = np.linspace(a, b, n)
    d = np.interp(xu, x1, y1) - np.interp(xu, x2, y2)
    out = []
    s = np.sign(d)
    for i in np.flatnonzero(s[:-1] * s[1:] < 0):
        t = d[i] / (d[i] - d[i + 1])
        xi = xu[i] + t * (xu[i + 1] - xu[i])
        out.append({"x": float(xi), "y": float(np.interp(xi, x1, y1))})
    # merge near-duplicates caused by noise
    merged = []
    for p in out:
        if merged and abs(p["x"] - merged[-1]["x"]) < 0.005 * (b - a):
            continue
        merged.append(p)
    return merged


def zero_crossings(x, y) -> list:
    s = np.sign(y)
    out = []
    for i in np.flatnonzero(s[:-1] * s[1:] < 0):
        t = y[i] / (y[i] - y[i + 1])
        out.append(float(x[i] + t * (x[i + 1] - x[i])))
    return out


def extrema(x, y, prominence_frac: float = 0.03) -> dict:
    """Global and local extrema with a prominence threshold relative to the y range."""
    n = len(y)
    if n == 0:
        return {}
    gi, gj = int(np.argmax(y)), int(np.argmin(y))
    prom = prominence_frac * (np.ptp(y) or 1)
    maxima, minima = [], []
    w = max(3, n // 50)
    for i in range(1, n - 1):
        lo, hi = max(0, i - w), min(n, i + w + 1)
        seg = y[lo:hi]
        if y[i] == seg.max() and y[i] - min(y[lo:i + 1].min(), y[i:hi].min()) > prom and (not maxima or i - maxima[-1] > w):
            maxima.append(i)
        if y[i] == seg.min() and max(y[lo:i + 1].max(), y[i:hi].max()) - y[i] > prom and (not minima or i - minima[-1] > w):
            minima.append(i)
    return {"start": {"x": float(x[0]), "y": float(y[0])}, "end": {"x": float(x[-1]), "y": float(y[-1])},
            "global_max": {"x": float(x[gi]), "y": float(y[gi])}, "global_min": {"x": float(x[gj]), "y": float(y[gj])},
            "local_maxima": [{"x": float(x[i]), "y": float(y[i])} for i in maxima],
            "local_minima": [{"x": float(x[i]), "y": float(y[i])} for i in minima]}


def plateaus(x, y, slope_frac: float = 0.02, min_len_frac: float = 0.05) -> list:
    if len(x) < 10:
        return []
    xu = np.linspace(x.min(), x.max(), 500)
    yu = np.interp(xu, x, y)
    d = np.gradient(yu, xu)
    ref = (np.ptp(yu) / np.ptp(xu)) if np.ptp(xu) else 0
    flat = np.abs(d) < slope_frac * ref * 5 if ref else np.zeros_like(d, bool)
    out = []
    i = 0
    while i < len(flat):
        if flat[i]:
            j = i
            while j < len(flat) and flat[j]:
                j += 1
            if (xu[j - 1] - xu[i]) >= min_len_frac * np.ptp(xu):
                out.append({"x_from": float(xu[i]), "x_to": float(xu[j - 1]), "mean_y": float(yu[i:j].mean())})
            i = j
        else:
            i += 1
    return out
