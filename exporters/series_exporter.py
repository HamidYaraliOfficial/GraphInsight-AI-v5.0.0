"""Independent per-series export: one Word report + CSV + figures per curve."""
from __future__ import annotations

import copy
import io
import zipfile

from exporters.csv_exporter import series_csv


def single_series_project(project, sid):
    q = copy.deepcopy(project)
    q.series = [s for s in q.series if s.id == sid]
    m = q.analysis.get("math")
    if m:
        m = copy.deepcopy(m)
        m["series"] = {k: v for k, v in m["series"].items() if k == sid}
        m["comparisons"] = {}
        q.analysis["math"] = m
    q.name = f"{project.name} — {q.series[0].name if q.series else sid}"
    return q


def series_zip(project, original_rgb=None, processed_rgb=None) -> bytes:
    from exporters import chart_exporter as ce
    from exporters.word_exporter import build_word
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for s in project.series:
            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in s.name)
            q = single_series_project(project, s.id)
            z.writestr(f"{safe}/{safe}.csv", series_csv(project, s))
            z.writestr(f"{safe}/{safe}_report.docx", build_word(q, original_rgb, processed_rgb, max_rows_per_series=200))
            for n, f in ce.all_figures(q, None).items():
                z.writestr(f"{safe}/{n}.png", ce.to_bytes(f, "png"))
    return buf.getvalue()
