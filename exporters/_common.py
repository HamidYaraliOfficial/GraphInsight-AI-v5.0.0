"""Shared helpers for exporters: tidy tables (pandas) built from a project."""
from __future__ import annotations

import pandas as pd

from config.constants import SOURCE_LABELS, STATUS_LABELS_FA


def points_frame(project, series=None) -> pd.DataFrame:
    rows = []
    for s in ([series] if series else project.series):
        for p in s.points:
            rows.append({"series": s.name, "index": p.index, "x": p.x, "y": p.y, "pixel_x": p.px, "pixel_y": p.py,
                         "y_err_plus": p.y_err_plus, "y_err_minus": p.y_err_minus, "color": s.color,
                         "confidence": p.confidence, "status": p.status, "status_fa": STATUS_LABELS_FA.get(p.status, p.status),
                         "method": p.method, "source": SOURCE_LABELS.get(p.source, p.source)})
    cols = ["series", "index", "x", "y", "pixel_x", "pixel_y", "y_err_plus", "y_err_minus", "color", "confidence",
            "status", "status_fa", "method", "source"]
    df = pd.DataFrame(rows, columns=cols)
    return df


def metadata_rows(project) -> list[tuple[str, object]]:
    c = project.chart
    m = project.image_meta
    unk = "Unknown / نامشخص (not present or not readable in image)"
    return [
        ("Project", project.name), ("Project ID", project.id), ("Created", project.created_at),
        ("Modified", project.modified_at), ("File name", m.get("file_name")), ("Format", m.get("format")),
        ("Image size (px)", f"{m.get('width_px')} × {m.get('height_px')}"), ("DPI", str(m.get("dpi") or "not stored")),
        ("Chart type", f"{c.chart_type} (confidence {c.chart_type_confidence}, source {c.chart_type_source})"),
        ("Title", c.title or unk), ("X-axis label", c.x_label or unk), ("X unit", c.x_unit or unk),
        ("Y-axis label", c.y_label or unk), ("Y unit", c.y_unit or unk),
        ("Secondary Y label", c.y2_label or "—"), ("Number of axes", c.num_axes),
        ("Legend entries", ", ".join(s.name for s in project.series) or "—"),
        ("Series count", len(project.series)), ("Total points", project.total_points()),
        ("OCR used", "yes" if c.ocr_used else "no (manual calibration)"),
        ("Pre-processing", "; ".join(project.settings.get("preprocess_steps", [])) or "none"),
    ]


def calibration_rows(project) -> list[dict]:
    out = []
    for cal in (project.calib_x, project.calib_y, project.calib_y2):
        if not cal.ready and not cal.ref_points:
            continue
        for r in cal.ref_points:
            out.append({"axis": cal.axis, "scale": cal.scale, "pixel": r[0], "value": r[1],
                        "residual_px": _res(cal, r), "source": cal.source})
    return out


def _res(cal, r):
    try:
        return float(cal.to_pixel(r[1]) - r[0])
    except Exception:  # noqa: BLE001
        return None


def calibration_summary(project) -> list[dict]:
    out = []
    for cal in (project.calib_x, project.calib_y, project.calib_y2):
        if cal.ready:
            out.append({"axis": cal.axis, "scale": cal.scale, "a (T/px)": cal.a, "b": cal.b, "rms_px": cal.error_px,
                        "max_px": cal.max_error_px, "ticks": len(cal.ref_points), "verified (≥3 ticks)": cal.verified,
                        "source": cal.source, "notes": "; ".join(cal.notes)})
    return out
