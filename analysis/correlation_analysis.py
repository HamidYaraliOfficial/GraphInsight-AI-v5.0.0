"""Comparisons between series on a common x grid."""
from __future__ import annotations

import numpy as np

from analysis.statistical_analysis import pearson, spearman


def common_grid(curves: dict, n: int = 400):
    lo = max(c[0].min() for c in curves.values())
    hi = min(c[0].max() for c in curves.values())
    if hi <= lo:
        return None, {}
    xu = np.linspace(lo, hi, n)
    return xu, {k: np.interp(xu, c[0], c[1]) for k, c in curves.items()}


def pairwise(curves: dict) -> list:
    names = list(curves)
    out = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            xu, g = common_grid({a: curves[a], b: curves[b]})
            if xu is None:
                out.append({"a": a, "b": b, "error": "No overlapping x range"})
                continue
            ya, yb = g[a], g[b]
            d = ya - yb
            rel = np.where(np.abs(yb) > 1e-12, d / np.abs(yb) * 100, np.nan)
            pr = pearson(ya, yb); sp = spearman(ya, yb)
            # shape similarity: correlation of z-normalised curves + normalised RMS distance
            za = (ya - ya.mean()) / (ya.std() or 1); zb = (yb - yb.mean()) / (yb.std() or 1)
            out.append({"a": a, "b": b, "x_range": [float(xu[0]), float(xu[-1])],
                        "mean_difference": float(d.mean()), "mean_abs_difference": float(np.abs(d).mean()),
                        "rms_difference": float(np.sqrt((d ** 2).mean())),
                        "max_abs_difference": float(np.abs(d).max()), "x_at_max_difference": float(xu[np.argmax(np.abs(d))]),
                        "median_relative_difference_%": float(np.nanmedian(rel)) if np.isfinite(rel).any() else None,
                        "pearson_r": pr["r"] if pr else None, "spearman_rho": sp["rho"] if sp else None,
                        "shape_similarity": float(1 - np.sqrt(((za - zb) ** 2).mean()) / 2)})
    return out


def ranking(summary: dict) -> dict:
    """Rank series by measurable criteria."""
    keys = ["y_max", "y_at_end", "auc", "max_slope", "x_at_y_max", "x_end"]
    out = {}
    for k in keys:
        vals = [(n, s.get(k)) for n, s in summary.items() if s.get(k) is not None]
        out[k] = [n for n, _ in sorted(vals, key=lambda t: -t[1])]
    return out
