"""Descriptive statistics and correlation with honest significance reporting."""
from __future__ import annotations

import math

import numpy as np

from analysis._special import norm_sf, t_sf2


def describe(v) -> dict:
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    n = len(v)
    if n == 0:
        return {"n": 0}
    m = float(v.mean())
    sd = float(v.std(ddof=1)) if n > 1 else float("nan")
    q = np.percentile(v, [1, 5, 10, 25, 50, 75, 90, 95, 99])
    c = v - m
    m2 = float((c ** 2).mean())
    skew = float((c ** 3).mean() / m2 ** 1.5) if m2 > 0 else float("nan")
    kurt = float((c ** 4).mean() / m2 ** 2 - 3) if m2 > 0 else float("nan")
    vals, cnt = np.unique(np.round(v, 6), return_counts=True)
    mode = float(vals[np.argmax(cnt)]) if cnt.max() > 1 else None
    return {"n": n, "mean": m, "median": float(q[4]), "mode": mode, "variance": sd ** 2 if n > 1 else float("nan"),
            "std": sd, "min": float(v.min()), "max": float(v.max()), "range": float(np.ptp(v)),
            "q1": float(q[3]), "q3": float(q[5]), "iqr": float(q[5] - q[3]),
            "percentiles": {p: float(x) for p, x in zip([1, 5, 10, 25, 50, 75, 90, 95, 99], q)},
            "skewness": skew, "excess_kurtosis": kurt, "cv_%": (sd / m * 100) if m else None,
            "mode_note": None if mode is not None else "No repeated value (continuous data) — mode undefined"}


def _rank(a):
    o = np.argsort(a, kind="mergesort")
    r = np.empty(len(a)); r[o] = np.arange(1, len(a) + 1)
    # average ties
    ua, inv, cnt = np.unique(a, return_inverse=True, return_counts=True)
    sums = np.bincount(inv, weights=r)
    return (sums / cnt)[inv]


def pearson(x, y):
    n = len(x)
    if n < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    r = float(np.corrcoef(x, y)[0, 1])
    r = max(-1.0, min(1.0, r))
    t = r * math.sqrt((n - 2) / max(1e-300, 1 - r * r))
    p = t_sf2(t, n - 2)
    z = math.atanh(min(0.999999, max(-0.999999, r)))
    se = 1 / math.sqrt(n - 3) if n > 3 else float("nan")
    ci = [math.tanh(z - 1.96 * se), math.tanh(z + 1.96 * se)] if n > 3 else None
    return {"r": r, "r2": r * r, "t": t, "p_value": p, "ci95": ci, "n": n}


def spearman(x, y):
    if len(x) < 3:
        return None
    res = pearson(_rank(x), _rank(y))
    if res:
        res = {"rho": res["r"], "p_value": res["p_value"], "n": res["n"]}
    return res


def kendall(x, y, max_n: int = 2000):
    n = len(x)
    if n < 3:
        return None
    if n > max_n:
        idx = np.linspace(0, n - 1, max_n).astype(int); x, y = x[idx], y[idx]; n = max_n
    dx = np.sign(x[:, None] - x[None, :]); dy = np.sign(y[:, None] - y[None, :])
    iu = np.triu_indices(n, 1)
    s = float((dx[iu] * dy[iu]).sum())
    n0 = n * (n - 1) / 2
    t1 = float((dx[iu] == 0).sum()); t2 = float((dy[iu] == 0).sum())
    denom = math.sqrt((n0 - t1) * (n0 - t2))
    tau = s / denom if denom else float("nan")
    var = n * (n - 1) * (2 * n + 5) / 18
    z = s / math.sqrt(var)
    return {"tau_b": tau, "p_value": 2 * norm_sf(abs(z)), "n": n}


def linear_regression(x, y) -> dict:
    n = len(x)
    if n < 3:
        return {"error": "n<3"}
    X = np.column_stack([x, np.ones(n)])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    s2 = float(res @ res) / (n - 2)
    cov = s2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    t = beta / se
    return {"slope": float(beta[0]), "intercept": float(beta[1]), "slope_se": float(se[0]), "intercept_se": float(se[1]),
            "slope_p": t_sf2(float(t[0]), n - 2), "intercept_p": t_sf2(float(t[1]), n - 2),
            "r2": float(1 - (res @ res) / ((y - y.mean()) @ (y - y.mean()))), "n": n}


def covariance(x, y):
    return float(np.cov(x, y, ddof=1)[0, 1]) if len(x) > 1 else float("nan")


def correlation_block(x, y, digitized: bool = True) -> dict:
    out = {"pearson": pearson(x, y), "spearman": spearman(x, y), "kendall": kendall(x, y),
           "covariance": covariance(x, y), "linear_regression": linear_regression(x, y)}
    if digitized:
        out["significance_note"] = ("p-values assume independent observations. Points digitised from a drawn curve "
                                    "are not independent measurements, so p-values are reported for completeness "
                                    "only and must not be used as evidence about the original experiment.")
    return out
