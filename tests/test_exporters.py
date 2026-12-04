import io
import json
import zipfile

from analysis.mathematical_analysis import analyze_project
from exporters.csv_exporter import all_csv
from exporters.excel_exporter import build_excel
from exporters.json_exporter import load_project_json, project_json
from exporters.word_exporter import build_word
from exporters.zip_exporter import build_zip


def test_full_export(calibrated_project, tmp_path):
    p, rgb, _ = calibrated_project
    analyze_project(p)
    x = build_excel(p)
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(x))
    for n in ("Overview", "Original_Metadata", "Axis_Calibration", "Extracted_Data", "Series_1", "Series_4", "Curve_Fitting",
              "Model_Parameters", "Statistical_Analysis", "Derivatives", "Integrals", "Intersections", "Error_Analysis",
              "Confidence", "Processing_Log"):
        assert n in wb.sheetnames
    assert str(wb["Series_1"]["H5"].value).startswith("=")
    assert build_word(p, rgb, rgb)[:2] == b"PK"
    q = load_project_json(project_json(p))
    assert q.total_points() == p.total_points()
    assert len(all_csv(p)) == 1 + len(p.series)
    z = zipfile.ZipFile(io.BytesIO(build_zip(p, rgb, rgb)))
    assert any(n.endswith(".xlsx") for n in z.namelist()) and any(n.endswith(".pdf") for n in z.namelist())


def test_storage_roundtrip(calibrated_project, tmp_path):
    from storage.database import Database
    from storage.history_manager import HistoryManager
    from storage.project_manager import ProjectManager
    p, rgb, _ = calibrated_project
    pm = ProjectManager(Database(tmp_path / "t.db"))
    q = pm.create("t", rgb, {"file_name": "t.png"})
    q.series = p.series; q.calib_x, q.calib_y = p.calib_x, p.calib_y
    h = HistoryManager(pm.db, q.id)
    h.record(q, "a")
    q.series = q.series[:1]; h.record(q, "b")
    assert len(h.undo().series) == 4 and len(h.redo().series) == 1
    r = pm.import_zip(pm.export_zip(q.id))
    assert r.id != q.id and pm.image(r.id) is not None
