"""Pixel <-> data coordinate helpers."""
from __future__ import annotations

import numpy as np

from models.data_models import AxisCalibration


def pixels_to_data(px, py, cx: AxisCalibration, cy: AxisCalibration):
    return cx.to_value(px), cy.to_value(py)


def data_to_pixels(x, y, cx: AxisCalibration, cy: AxisCalibration):
    return cx.to_pixel(x), cy.to_pixel(y)


def pixel_uncertainty(px, py, cx: AxisCalibration, cy: AxisCalibration, sigma_px: float = 0.5):
    """Propagate a ±sigma_px pixel uncertainty (+ calibration RMS) to data units."""
    sx = np.hypot(sigma_px, cx.error_px or 0.0)
    sy = np.hypot(sigma_px, cy.error_px or 0.0)
    return cx.value_per_pixel(px) * sx, cy.value_per_pixel(py) * sy


def in_area(px, py, area: dict, tol: float = 1.5):
    px, py = np.asarray(px), np.asarray(py)
    return (px >= area["x0"] - tol) & (px <= area["x1"] + tol) & (py >= area["y0"] - tol) & (py <= area["y1"] + tol)
