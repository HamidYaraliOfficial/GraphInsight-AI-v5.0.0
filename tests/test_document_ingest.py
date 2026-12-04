"""Tests for PDF/Word figure, table and text extraction, chart classification, and
the batch pipeline that turns extracted charts into fully analysed projects."""
import io

import numpy as np
import pytest

from core import document_ingest as di


def _make_chart_png():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = np.linspace(0, 10, 200)
    fig, ax = plt.subplots(figsize=(5, 3.5), dpi=100)
    ax.plot(x, 2 * x + 1, color="tab:red", lw=2, label="A")
    ax.plot(x, 0.5 * np.exp(0.3 * x), color="tab:blue", lw=2, label="B")
    ax.set_xlim(0, 10); ax.set_ylim(0, 25); ax.legend()
    b = io.BytesIO(); fig.savefig(b, format="png"); plt.close(fig)
    return b.getvalue()


def _make_test_docx(chart_png):
    from docx import Document
    doc = Document()
    doc.add_heading("Smith2023 - A Study", 0)
    doc.add_paragraph("Abstract: tensile strength of 45.2 MPa with accuracy of 92.3% using Random Forest. "
                      "The limitation of this work is the dataset size was limited to 120 samples.")
    t = doc.add_table(rows=3, cols=3)
    for row, vals in zip(t.rows, [["Method", "Accuracy", "F1"], ["Random Forest", "92.3%", "0.89"], ["SVM", "87.1%", "0.81"]]):
        for cell, v in zip(row.cells, vals):
            cell.text = v
    doc.add_paragraph("Figure 1: Force-displacement curve of specimen A")
    doc.add_picture(io.BytesIO(chart_png))
    b = io.BytesIO(); doc.save(b)
    return b.getvalue()


def test_chart_likelihood_separates_chart_from_photo():
    chart = np.asarray(__import__("PIL.Image", fromlist=["Image"]).open(io.BytesIO(_make_chart_png())).convert("RGB"))
    rng = np.random.default_rng(0)
    photo = np.clip(rng.normal(130, 40, (300, 400, 3)), 0, 255).astype(np.uint8)
    cs, _ = di.chart_likelihood(chart)
    ps, _ = di.chart_likelihood(photo)
    assert cs > 0.6 and ps < 0.3


def test_docx_image_table_text_extraction():
    chart_png = _make_chart_png()
    data = _make_test_docx(chart_png)
    imgs = di.extract_document(data, "paper_test.docx")
    assert len(imgs) == 1 and imgs[0].is_chart
    assert imgs[0].caption and "Figure 1" in imgs[0].caption
    tables = di.extract_tables_docx(data)
    assert tables and tables[0]["rows"][0] == ["Method", "Accuracy", "F1"]
    text = di.extract_text(data, "paper_test.docx")
    assert "92.3%" in text and "tensile strength" in text


def test_batch_pipeline_builds_calibrated_projects(tmp_path):
    from core.batch_pipeline import build_projects, ingest_sources
    from storage.database import Database
    from storage.project_manager import ProjectManager
    chart_png = _make_chart_png()
    data = _make_test_docx(chart_png)
    docs, plain = ingest_sources([("paper_test.docx", data)])
    assert len(docs) == 1 and len(docs[0].chart_images) == 1
    pm = ProjectManager(Database(tmp_path / "t.db"))
    projects = build_projects(pm, docs, plain)
    assert len(projects) == 1
    p = projects[0]
    assert p.image_meta.get("source_document") == "paper_test.docx"
    assert "Figure" in p.name or "Force" in p.name
