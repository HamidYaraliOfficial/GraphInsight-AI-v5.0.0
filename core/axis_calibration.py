"""Axis calibration: builds AxisCalibration objects from (pixel, value) pairs,
auto-detects log scales and validates consistency with 3+ ticks."""
from __future__ import annotations

import numpy as np

from models.data_models import AxisCalibration


def detect_scale(values) -> str:
    """Infer the scale from tick values (assumed equally spaced in pixels)."""
    v = np.asarray(values, dtype=float)
    if len(v) < 3:
        return "linear"
    d = np.diff(v)
    if np.allclose(d, d.mean(), rtol=0.02, atol=1e-12):
        return "linear"
    if np.all(v > 0):
        r = v[1:] / v[:-1]
        if np.allclose(r, r.mean(), rtol=0.02):
            if abs(r.mean() - 2) < 0.05 or abs(r.mean() - 0.5) < 0.02:
                return "log2"
            if abs(np.log(r.mean()) - 1) < 0.02:
                return "ln"
            return "log10"
    return "linear"


def calibrate(axis: str, refs, scale: str | None = None, source: str = "manual") -> AxisCalibration:
    """refs: [[pixel, value, (conf)], ...]. Fits and validates."""
    refs = [list(r) for r in refs if r is not None and len(r) >= 2 and r[1] is not None]
    refs = sorted(refs, key=lambda r: r[0])
    if scale is None:
        scale = detect_scale([r[1] for r in refs])
    cal = AxisCalibration(axis=axis, scale=scale, ref_points=refs, source=source)
    cal.fit()
    if cal.verified and cal.max_error_px is not None and cal.max_error_px > 3:
        cal.notes.append(f"Max tick residual {cal.max_error_px:.1f}px — check tick values / scale type.")
        # robust retry: drop worst tick if >=4 ticks
        if len(refs) >= 4:
            t = cal._t([r[1] for r in refs])
            res = np.abs((t - cal.b) / cal.a - np.array([r[0] for r in refs]))
            k = int(np.argmax(res))
            cal2 = AxisCalibration(axis=axis, scale=scale, ref_points=[r for i, r in enumerate(refs) if i != k], source=source)
            cal2.fit()
            if cal2.max_error_px < 1.5:
                cal2.notes.append(f"Excluded inconsistent tick (pixel {refs[k][0]:.1f}, value {refs[k][1]}).")
                return cal2
    if not cal.verified:
        cal.notes.append("Only 2 reference ticks: calibration cannot be cross-checked (3+ recommended).")
    return cal


def auto_calibrate(ticks_ocr: list, axis: str, min_conf: float = 0.4):
    """Use OCR tick values if consistent; returns AxisCalibration or None."""
    refs = [r for r in ticks_ocr if (len(r) < 3 or r[2] >= min_conf)]
    refs = [r for r in refs if r[1] is not None]
    if len(refs) < 2:
        return None
    try:
        cal = calibrate(axis, refs, source="ocr")
    except ValueError:
        return None
    # values must be monotonic with pixel
    vals = [r[1] for r in sorted(cal.ref_points, key=lambda r: r[0])]
    if not (all(np.diff(vals) > 0) or all(np.diff(vals) < 0)):
        return None
    if cal.verified and cal.max_error_px > 2.5:
        cal.notes.append("OCR calibration inconsistent; please verify manually.")
    return cal


def calibration_confidence(cal: AxisCalibration) -> float:
    if not cal.ready:
        return 0.0
    base = 0.6 if not cal.verified else 0.85
    if cal.source == "ocr":
        confs = [r[2] for r in cal.ref_points if len(r) > 2 and isinstance(r[2], (int, float))]
        if confs:
            base *= 0.7 + 0.3 * float(np.mean(confs))
    if cal.verified and cal.max_error_px is not None:
        base += 0.15 * max(0.0, 1 - cal.max_error_px / 3.0)
    return round(min(1.0, base), 3)
