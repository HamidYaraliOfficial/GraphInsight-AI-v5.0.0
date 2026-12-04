"""Digitisation uncertainty: pixel → data unit propagation and bootstrap of fitted params."""
from __future__ import annotations

import numpy as np

from core.coordinate_transform import pixel_uncertainty


def point_uncertainties(project, series, sigma_px: float = 0.5) -> dict:
    pts = [p for p in series.points if p.px is not None and p.x is not None]
    if not pts or not project.calibrated:
        return {}
    px = np.array([p.px for p in pts]); py = np.array([p.py for p in pts])
    ux, uy = pixel_uncertainty(px, py, project.calib_x, project.calib_for(series), sigma_px)
    lw = max(series.line_thickness, 1.0)
    ux2, uy2 = pixel_uncertainty(px, py, project.calib_x, project.calib_for(series), max(sigma_px, lw / 4))
    return {"sigma_px": sigma_px, "median_ux": float(np.median(ux)), "median_uy": float(np.median(uy)),
            "median_ux_linewidth": float(np.median(ux2)), "median_uy_linewidth": float(np.median(uy2)),
            "note": "Uncertainty from ±σ pixel localisation combined with calibration RMS; line-width version uses σ = line width / 4."}


def bootstrap_params(model_name, x, y, n_boot: int = 200, seed: int = 0) -> dict:
    from analysis.curve_fitting import MODELS, fit_model_fast
    rng = np.random.default_rng(seed)
    n = len(x)
    ps = []
    # block bootstrap (blocks of ~5% length) — respects serial correlation of digitised curves
    b = max(3, n // 20)
    for _ in range(n_boot):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, max(1, n - b))
            idx.extend(range(s, min(n, s + b)))
        idx = np.array(idx[:n])
        try:
            p = fit_model_fast(model_name, x[idx], y[idx])
            if p is not None and np.all(np.isfinite(p)):
                ps.append(np.asarray(p, float))
        except Exception:  # noqa: BLE001
            continue
    if len(ps) < 20:
        return {"error": "Bootstrap failed"}
    ps = np.array(ps)
    names = MODELS[model_name]["p"]
    return {"method": f"Moving-block bootstrap (B={len(ps)}, block={b})",
            "ci95": {nm: [float(np.percentile(ps[:, i], 2.5)), float(np.percentile(ps[:, i], 97.5))] for i, nm in enumerate(names)},
            "std": {nm: float(ps[:, i].std()) for i, nm in enumerate(names)}}
