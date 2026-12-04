"""Confidence scores for points, series, calibration and the overall extraction."""
from __future__ import annotations

import numpy as np

from core.axis_calibration import calibration_confidence

FLAG_CONF = {0: 0.95, 1: 0.65, 2: 0.7, 3: 0.3}


def point_confidence(flag: int, run_len: float, thickness: float, cal_conf: float, ambiguous_overlap: bool = False) -> float:
    c = FLAG_CONF.get(int(flag), 0.5)
    if flag in (0, 1) and thickness > 0 and run_len > 0:
        r = run_len / thickness
        if r > 1.8:  # blob / overlap / marker
            c *= 0.85
    if ambiguous_overlap:
        c *= 0.7
    return round(float(c * (0.4 + 0.6 * cal_conf)), 3)


def series_confidence(points, coverage: float, warnings: list) -> float:
    if not points:
        return 0.0
    c = float(np.mean([p.confidence for p in points]))
    c *= 0.6 + 0.4 * min(1.0, coverage)
    c *= 0.9 ** len(warnings)
    return round(c, 3)


def quality_assessment(project, image_quality: dict) -> dict:
    cx = calibration_confidence(project.calib_x)
    cy = calibration_confidence(project.calib_y)
    ocr = project.chart.ocr_details or {}
    ocr_score = ocr.get("score")
    if ocr_score is None:
        ocr_score = 0.0 if not project.chart.ocr_used else 0.5
    sep = [s.confidence for s in project.series] or [0.0]
    covd = project.analysis.get("coverage", {})
    coverage = float(np.mean([v.get("coverage", 0) for v in covd.values()])) if covd else 0.0
    parts = {
        "image_resolution_clarity": image_quality.get("score", 0.0),
        "axis_calibration": round((cx + cy) / 2, 3),
        "ocr": round(float(ocr_score), 3),
        "curve_separation": round(float(np.mean(sep)), 3),
        "point_coverage": round(coverage, 3),
    }
    w = {"image_resolution_clarity": 0.15, "axis_calibration": 0.35, "ocr": 0.1, "curve_separation": 0.25, "point_coverage": 0.15}
    overall = sum(parts[k] * w[k] for k in parts)
    grade = "A" if overall >= 0.85 else "B" if overall >= 0.7 else "C" if overall >= 0.5 else "D"
    return {"components": parts, "weights": w, "overall": round(overall, 3), "grade": grade}
