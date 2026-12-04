"""Numerical integration: trapezoidal, composite Simpson (uniform resampling), cumulative
integral, area between curves."""
from __future__ import annotations

import numpy as np


def trapezoid(x, y):
    return float(np.sum((x[1:] - x[:-1]) * (y[1:] + y[:-1]) / 2.0))


def simpson(x, y, n: int = 1001):
    xu = np.linspace(x.min(), x.max(), n if n % 2 else n + 1)
    yu = np.interp(xu, x, y)
    h = xu[1] - xu[0]
    return float(h / 3 * (yu[0] + yu[-1] + 4 * yu[1:-1:2].sum() + 2 * yu[2:-1:2].sum()))


def cumulative(x, y):
    c = np.concatenate([[0.0], np.cumsum((x[1:] - x[:-1]) * (y[1:] + y[:-1]) / 2.0)])
    return c


def integrals(x, y, a=None, b=None) -> dict:
    if len(x) < 2:
        return {"error": "Need ≥2 points"}
    a = x.min() if a is None else max(a, x.min())
    b = x.max() if b is None else min(b, x.max())
    m = (x >= a) & (x <= b)
    xs, ys = x[m], y[m]
    if len(xs) < 2:
        return {"error": "Interval contains <2 points"}
    t = trapezoid(xs, ys); s = simpson(xs, ys)
    absarea = trapezoid(xs, np.abs(ys))
    return {"interval": [float(a), float(b)], "trapezoidal": t, "simpson": s,
            "abs_area": absarea, "method_discrepancy": abs(t - s),
            "cumulative_x": xs.tolist(), "cumulative": cumulative(xs, ys).tolist(),
            "method": "Trapezoidal rule on extracted points; composite Simpson on uniform linear resampling (n=1001)",
            "units_note": "Result unit = (x unit)·(y unit), e.g. N·mm = mJ for force–displacement."}


def area_between(x1, y1, x2, y2, n: int = 1000) -> dict:
    a, b = max(x1.min(), x2.min()), min(x1.max(), x2.max())
    if b <= a:
        return {"error": "No common x range"}
    xu = np.linspace(a, b, n)
    d = np.interp(xu, x1, y1) - np.interp(xu, x2, y2)
    return {"interval": [float(a), float(b)], "signed_area": trapezoid(xu, d), "abs_area": trapezoid(xu, np.abs(d)),
            "mean_difference": float(d.mean()), "max_abs_difference": float(np.abs(d).max()),
            "x_at_max_difference": float(xu[int(np.argmax(np.abs(d)))])}
