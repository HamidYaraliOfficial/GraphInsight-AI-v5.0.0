import json

import numpy as np
from PIL import Image

from tools.validate import evaluate


def test_pam_four_series_detected(calibrated_project):
    p, rgb, meta = calibrated_project
    assert len(p.series) == 4
    assert p.chart.x_label is None  # no x-axis title in the image -> must stay unknown


def test_accuracy_all_samples(sample_dir):
    for name in ("pam_force_sample", "linear_single", "exponential_grid", "log_axis", "close_curves"):
        r = evaluate(name)
        assert "error" not in r, r
        for k, s in r["series"].items():
            assert s["found"], (name, k)
            assert s["MAE_%range"] < 1.0, (name, k, s)
            assert s["coverage"] > 0.9


def test_markers_and_error_bars(sample_dir):
    r = evaluate("markers_errorbars")
    s = r["series"]["pts"]
    assert s["precision"] == 1.0 and s["recall"] == 1.0
    assert s["error_bar_MAE"] < 0.1


def test_point_provenance(calibrated_project):
    p, _, _ = calibrated_project
    st = {q.status for s in p.series for q in s.points}
    assert st <= {"reconstructed", "interpolated", "marker", "manual", "vector"}
    assert all(0 <= q.confidence <= 1 for s in p.series for q in s.points)
