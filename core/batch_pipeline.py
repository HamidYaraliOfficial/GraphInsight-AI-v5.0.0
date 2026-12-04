"""Orchestrates the multi-source workflow:

  images (one or many)            -> one project per image
  PDF / DOCX document(s)          -> extract embedded figures -> chart-likely ones
                                      each become their own project, named after
                                      the source document + page/figure number
  any mix of the above            -> one flat list of projects, ready for the
                                      combined export in exporters/batch_exporter.py

Also extracts plain tables and full text from documents for the Smart Extraction
page, independent of whether a figure in that document was treated as a chart.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from config.settings import ALLOWED_DOC_EXT
from core import document_ingest as di
from core.image_loader import LoadError, image_meta, load_bytes
from core.pipeline import ExtractionOptions, analyze_image
from models.data_models import Project


@dataclass
class DocumentArtifacts:
    filename: str
    text: str = ""
    tables: list = field(default_factory=list)
    all_images: list = field(default_factory=list)       # every ExtractedImage found
    chart_images: list = field(default_factory=list)      # subset classified as charts


def ingest_sources(files: list[tuple[str, bytes]], chart_threshold: float = 0.3) -> tuple[list[DocumentArtifacts], list]:
    """files: [(filename, bytes), ...]. Returns (document_artifacts, plain_images)
    where plain_images is a list of (name, rgb, meta) for files that were images
    (not documents) — so the caller can digitize both uniformly."""
    docs: list[DocumentArtifacts] = []
    plain: list = []
    for name, data in files:
        ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in ALLOWED_DOC_EXT:
            da = DocumentArtifacts(filename=name)
            try:
                da.text = di.extract_text(data, name)
            except Exception as e:  # noqa: BLE001
                da.text = f"[text extraction failed: {e}]"
            try:
                da.tables = di.extract_tables(data, name)
            except Exception:  # noqa: BLE001
                da.tables = []
            try:
                da.all_images = di.extract_document(data, name, threshold=chart_threshold)
                da.chart_images = [im for im in da.all_images if im.is_chart]
            except Exception as e:  # noqa: BLE001
                da.all_images = []; da.chart_images = []
                da.text += f"\n[image extraction failed: {e}]"
            docs.append(da)
        else:
            try:
                for li in load_bytes(data, name):
                    plain.append((name, li.rgb, image_meta(li, len(data)), li.vector_paths))
            except LoadError as e:
                plain.append((name, None, {"error": str(e)}, None))
    return docs, plain


def build_projects(manager, docs: list[DocumentArtifacts], plain: list, opt: ExtractionOptions | None = None,
                   progress=None) -> list:
    """Create and fully analyze one Project per chart image (plain or extracted from
    a document). Returns the list of saved Project objects, in input order."""
    opt = opt or ExtractionOptions()
    items = []
    for name, rgb, meta, vec in plain:
        if rgb is None:
            continue
        items.append((name, rgb, meta, vec, None, None))
    for da in docs:
        for im in da.chart_images:
            meta = {"file_name": f"{da.filename} (p{im.page})", "format": "embedded", "width_px": im.rgb.shape[1],
                    "height_px": im.rgb.shape[0], "source_document": da.filename, "source_page": im.page,
                    "source_caption": im.caption, "chart_score": round(im.chart_score, 3), "chart_reason": im.reason}
            items.append((im.suggested_name, im.rgb, meta, None, da.filename, im.page))
    projects = []
    n = max(1, len(items))
    for i, (name, rgb, meta, vec, src_doc, src_page) in enumerate(items):
        if progress:
            progress(i / n, f"Processing {name}")
        proj_name = name.rsplit(".", 1)[0] if "." in name and not src_doc else name
        p = manager.create(proj_name, rgb, meta)
        if src_doc:
            p.add_log("project", f"Figure extracted from document '{src_doc}' (page {src_page})")
        try:
            work = analyze_image(rgb, p, opt, vector_paths=vec)
            manager.save_image(p.id, "processed", work["processed"])
            try:
                from analysis.mathematical_analysis import analyze_project
                analyze_project(p)
            except Exception as e:  # noqa: BLE001
                p.add_log("analysis", f"Automatic analysis failed: {e}", "warning")
            manager.save(p, "batch-analysis")
        except Exception as e:  # noqa: BLE001
            p.add_log("error", f"Pipeline failure: {e}", "error")
            manager.save(p, "batch-error")
        projects.append(p)
    if progress:
        progress(1.0, "Done")
    return projects
