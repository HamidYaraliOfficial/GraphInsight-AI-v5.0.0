"""Orchestrates the full mathematical + statistical analysis of a project.
Results are stored in project.analysis with explicit provenance."""
from __future__ import annotations

import numpy as np

from analysis import correlation_analysis as ca
from analysis import derivative_analysis as da
from analysis import integral_analysis as ia
from analysis import intersection_analysis as xa
from analysis import statistical_analysis as sa
from analysis.data_cleaning import clean_xy
from analysis.model_selection import rank_models
from analysis.uncertainty_analysis import bootstrap_params, point_uncertainties
from config.constants import DIGITIZED_DATA_CAVEAT, FIT_CAVEAT, SOURCE_FIT, SOURCE_MATH


def analyze_project(project, models=None, include_interpolated: bool = True, bootstrap: bool = False,
                    progress=None, criterion: str = "AICc", deriv_method: str = "central", smooth_window: int = 5) -> dict:
    if not project.calibrated:
        raise ValueError("Axes are not calibrated. Calibrate X and Y in 'Image Processing' first.")
    res = {"series": {}, "comparisons": {}, "caveats": [DIGITIZED_DATA_CAVEAT, FIT_CAVEAT],
           "provenance": {"fits": SOURCE_FIT, "derivatives/integrals/statistics": SOURCE_MATH}}
    curves, summary = {}, {}
    vis = [s for s in project.series if s.visible]
    for k, s in enumerate(vis):
        if progress:
            progress(k / max(1, len(vis)), f"Analysing {s.name}")
        d = clean_xy(s, include_interpolated)
        x, y = d["x"], d["y"]
        if len(x) < 3:
            res["series"][s.id] = {"name": s.name, "error": "Fewer than 3 calibrated points"}
            continue
        curves[s.name] = (x, y)
        ext = xa.extrema(x, y)
        der = da.derivatives(x, y, smooth_window, deriv_method)
        intg = ia.integrals(x, y)
        fits = rank_models(x, y, models, criterion=criterion)
        if bootstrap and fits.get("best"):
            fits["bootstrap"] = bootstrap_params(fits["best"], x, y)
        stats = {"x": sa.describe(d["x_raw"]), "y": sa.describe(d["y_raw"]),
                 "xy": sa.correlation_block(x, y, digitized=True)}
        r = {"name": s.name, "color": s.color, "n_points": int(len(d["x_raw"])), "n_unique_x": int(len(x)),
             "single_valued": bool(d["single_valued"]), "n_outliers_flagged": int(d["outliers"].sum()),
             "extrema": ext, "zero_crossings": xa.zero_crossings(x, y), "plateaus": xa.plateaus(x, y),
             "derivatives": der, "slope_segments": da.slope_segments(x, y), "integral": intg,
             "fits": fits, "statistics": stats, "uncertainty": point_uncertainties(project, s)}
        if not d["single_valued"]:
            r["warning"] = ("Curve is not single-valued in x (loops/vertical parts); y(x) fits and integrals "
                            "use x-averaged values and may be misleading.")
        res["series"][s.id] = r
        summary[s.name] = {"y_max": ext["global_max"]["y"], "x_at_y_max": ext["global_max"]["x"],
                           "y_at_end": ext["end"]["y"], "x_end": ext["end"]["x"],
                           "auc": intg.get("trapezoidal"), "max_slope": der.get("max_slope", {}).get("value")}
    if len(curves) >= 2:
        res["comparisons"]["pairwise"] = ca.pairwise(curves)
        inter, between = [], []
        names = list(curves)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                inter.append({"a": a, "b": b, "points": xa.intersections(*curves[a], *curves[b])})
                between.append({"a": a, "b": b, **ia.area_between(*curves[a], *curves[b])})
        res["comparisons"]["intersections"] = inter
        res["comparisons"]["area_between"] = between
        res["comparisons"]["ranking"] = ca.ranking(summary)
    res["summary"] = summary
    project.analysis.update({"math": res})
    res["methods"] = {"model_selection": criterion, "derivative": deriv_method, "smoothing_window": smooth_window,
                      "integration": "trapezoidal + Simpson"}
    project.add_log("analysis", f"Analysed {len(curves)} series; models={models or 'default'}; criterion={criterion}; derivative={deriv_method}")
    project.touch()
    return res


def best_fit(series_result: dict):
    f = series_result.get("fits", {})
    b = f.get("best")
    return next((r for r in f.get("ranked", []) if r["model"] == b), None)


def evaluate_fit(fit: dict, x):
    from analysis.curve_fitting import MODELS
    f = MODELS[fit["model"]]["f"]
    p = [fit["params"][k] for k in MODELS[fit["model"]]["p"]]
    with np.errstate(all="ignore"):
        return f(np.asarray(x, float), *p)
