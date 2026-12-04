"""Tests for the combined (multi-project) export: Excel, Word, PDF, CSV, JSON, ZIP."""
import io
import zipfile

from analysis.mathematical_analysis import analyze_project
from exporters import batch_exporter as be


def test_combined_exports(calibrated_project, sample_dir):
    import json as _json
    from PIL import Image

    from core.pipeline import analyze_image
    from models.data_models import Project
    p1, rgb1, _ = calibrated_project
    meta = _json.loads((sample_dir / "linear_single.json").read_text())
    rgb2 = __import__("numpy").asarray(Image.open(sample_dir / "linear_single.png").convert("RGB"))
    p2 = Project(name="linear_single")
    analyze_image(rgb2, p2)
    from core.axis_calibration import calibrate
    tk = p2.ticks["pixels"]
    p2.calib_x = calibrate("x", [[a, b] for a, b in zip(tk["x"], meta["x_ticks"])])
    p2.calib_y = calibrate("y", [[a, b] for a, b in zip(sorted(tk["y"], reverse=True), meta["y_ticks"])])
    p2.recompute_values()
    analyze_project(p2)
    projects = [p1, p2]
    images = {p1.id: {"original": rgb1, "processed": rgb1}, p2.id: {"original": rgb2, "processed": rgb2}}

    x = be.build_combined_excel(projects)
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(x))
    assert "Master_Overview" in wb.sheetnames
    assert sum(1 for n in wb.sheetnames if n.endswith("_Data")) == 2

    w = be.build_combined_word(projects, images)
    assert w[:2] == b"PK"
    pdf = be.build_combined_pdf(projects, images)
    assert pdf[:4] == b"%PDF"
    csv = be.combined_csv(projects)
    assert b"project" in csv.split(b"\n", 1)[0]
    j = be.build_combined_json(projects)
    assert b"GraphInsightAI-batch" in j

    z = zipfile.ZipFile(io.BytesIO(be.build_combined_zip(projects, images)))
    names = z.namelist()
    assert "Combined_Report.xlsx" in names and "Combined_all_points.csv" in names
    assert any(n.startswith("figures/") for n in names)
