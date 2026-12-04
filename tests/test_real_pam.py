"""Regression test on the user's real chart (sample_charts/pam_force_user.jpg):
fully automatic calibration, legend names, titles, no NaN, Excel without errors."""
import io
import math

import numpy as np
from PIL import Image

from analysis.mathematical_analysis import analyze_project
from core.pipeline import analyze_image
from exporters.excel_exporter import build_excel
from models.data_models import Project


def test_real_pam_fully_automatic(sample_dir):
    rgb = np.asarray(Image.open(sample_dir / "pam_force_user.jpg").convert("RGB"))
    p = Project(name="pam_user")
    analyze_image(rgb, p)
    assert p.calibrated
    assert [r[1] for r in p.calib_x.ref_points] == [0.0, 0.2, 0.4, 0.6, 0.8]
    assert sorted(r[1] for r in p.calib_y.ref_points) == [0.0, 10.0, 20.0, 30.0, 40.0]
    assert sorted(s.name for s in p.series) == sorted(["PAM", "PAMCZ3%", "PAMCZ1%", "PA"])
    assert p.chart.x_unit == "mm" and p.chart.y_unit == "N"
    assert all(q.x is not None and math.isfinite(q.x) and math.isfinite(q.y) for s in p.series for q in s.points)
    analyze_project(p)
    mx = {r["name"]: r["extrema"]["global_max"]["y"] for r in p.analysis["math"]["series"].values()}
    assert 38 < mx["PAMCZ3%"] < 41 and 8.5 < mx["PA"] < 11
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(build_excel(p)))
    assert "Analysis_4" in wb.sheetnames


def test_excel_uncalibrated_does_not_crash():
    from models.data_models import DataPoint, Series
    p = Project(name="raw")
    p.series = [Series(name="s", points=[DataPoint(px=1, py=2)])]
    assert build_excel(p)[:2] == b"PK"
