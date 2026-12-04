"""Fit all candidate models to a series and rank them.

Ranking: AICc (penalises parameters) is primary; models are only preferred over simpler
ones when ΔAICc > 2 and CV-RMSE does not deteriorate (> 10%). This avoids over-fitting."""
from __future__ import annotations

import numpy as np

from analysis.curve_fitting import DEFAULT_MODELS, fit_model, fit_to_dict, piecewise_linear, spline_fit


CRITERIA = {"AICc": "AICc + قاعده سادگی (پیشنهادی)", "BIC": "BIC (جریمه بیشتر برای پارامترها)",
            "CV_RMSE": "خطای اعتبارسنجی متقابل", "adj_R2": "R² تعدیلشده", "RMSE": "کمترین RMSE"}


def rank_models(x, y, models=None, cv_folds=5, criterion: str = "AICc") -> dict:
    models = models or DEFAULT_MODELS
    results = []
    for m in models:
        fr = fit_model(m, x, y, cv_folds=cv_folds)
        d = fit_to_dict(fr)
        results.append(d)
    ok = [r for r in results if r["success"] and np.isfinite(r["metrics"].get("AICc", np.inf))]
    failed = [r for r in results if not r["success"]]
    def _key(r):
        v = r["metrics"].get(criterion)
        if v is None or not np.isfinite(v):
            return np.inf
        return -v if criterion == "adj_R2" else v
    best = None
    if criterion != "AICc" and ok:
        ok.sort(key=lambda r: r["metrics"]["AICc"])
        a0 = ok[0]["metrics"]["AICc"]
        for r in ok:
            r["metrics"]["delta_AICc"] = float(r["metrics"]["AICc"] - a0)
        ok.sort(key=_key)
        best = ok[0]
        reason = (f"Selected '{best['label']}' by {criterion}; R²={best['metrics']['R2']:.5f}, "
                  f"RMSE={best['metrics']['RMSE']:.4g}, k={best['metrics']['k']}.")
        out = {"ranked": ok, "failed": failed, "best": best["model"], "selection_reason": reason, "criterion": criterion}
        out["spline"] = spline_fit(x, y)
        out["piecewise"] = piecewise_linear(x, y)
        return out
    ok.sort(key=lambda r: r["metrics"]["AICc"])
    if ok:
        best = ok[0]
        # parsimony: prefer a model with fewer params if within ΔAICc ≤ 2 and similar CV error
        for r in ok[1:]:
            if r["metrics"]["AICc"] - best["metrics"]["AICc"] > 2:
                break
            if r["metrics"]["k"] < best["metrics"]["k"]:
                cv_b, cv_r = best["metrics"].get("CV_RMSE"), r["metrics"].get("CV_RMSE")
                if cv_b is None or cv_r is None or cv_r <= 1.1 * cv_b:
                    best = r
        a0 = ok[0]["metrics"]["AICc"]
        wts = np.exp(-0.5 * np.array([r["metrics"]["AICc"] - a0 for r in ok]))
        wts = wts / wts.sum()
        for r, w in zip(ok, wts):
            r["metrics"]["akaike_weight"] = float(w)
            r["metrics"]["delta_AICc"] = float(r["metrics"]["AICc"] - a0)
    reason = None
    if best:
        reason = (f"Selected '{best['label']}' by AICc with parsimony rule (ΔAICc ≤ 2 → fewer parameters); "
                  f"R²={best['metrics']['R2']:.5f}, RMSE={best['metrics']['RMSE']:.4g}, k={best['metrics']['k']}.")
        if best["metrics"].get("Durbin_Watson") is not None and best["metrics"]["Durbin_Watson"] < 1.0:
            reason += (" Residuals are strongly autocorrelated (DW<1): expected for densely digitised curves; "
                       "parameter CIs are therefore optimistic.")
    out = {"ranked": ok, "failed": failed, "best": best["model"] if best else None, "selection_reason": reason}
    try:
        out["spline"] = spline_fit(x, y)
    except Exception as e:  # noqa: BLE001
        out["spline"] = {"error": str(e)}
    try:
        out["piecewise"] = piecewise_linear(x, y)
    except Exception as e:  # noqa: BLE001
        out["piecewise"] = {"error": str(e)}
    return out
