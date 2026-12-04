import numpy as np
import pytest

from core.axis_calibration import calibrate, detect_scale
from models.data_models import AxisCalibration


def test_linear_inverted_y():
    c = calibrate("y", [[500, 0], [400, 10], [300, 20], [200, 30]])
    assert c.verified and c.error_px < 1e-9
    assert np.isclose(c.to_value(350), 15)
    assert np.isclose(c.to_pixel(25), 250)


def test_log_scale_detection():
    assert detect_scale([1, 10, 100, 1000]) == "log10"
    assert detect_scale([1, 2, 4, 8]) == "log2"
    assert detect_scale([0, 5, 10]) == "linear"
    c = calibrate("y", [[400, 1], [300, 10], [200, 100], [100, 1000]])
    assert c.scale == "log10" and np.isclose(c.to_value(250), 10 ** 1.5)


def test_requires_two_ticks():
    with pytest.raises(ValueError):
        AxisCalibration(ref_points=[[1, 1]]).fit()


def test_bad_tick_detected_and_excluded():
    c = calibrate("x", [[100, 0], [200, 10], [300, 20], [400, 35], [500, 40]])
    assert any("Excluded" in n for n in c.notes)
    assert c.max_error_px < 1.5
