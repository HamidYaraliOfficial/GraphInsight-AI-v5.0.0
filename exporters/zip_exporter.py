"""Bundle every export into one ZIP."""
from __future__ import annotations

import io
import zipfile

from exporters import chart_exporter as ce
from exporters.csv_exporter import all_csv
from exporters.excel_exporter import build_excel
from exporters.json_exporter import project_json
from exporters.pdf_exporter import build_pdf
from exporters.word_exporter import build_word


def text_summary(project) -> str:
    from analysis.scientific_interpretation import interpret
    it = interpret(project)
    lines = [f"GraphInsight AI — {project.name}", "=" * 60, ""] + it["en"] + ["", "---- فارسی ----"] + it["fa"]
    return "\n".join(lines)


def build_zip(project, original_rgb=None, processed_rgb=None, parts=None, progress=None) -> bytes:
    parts = parts or ["xlsx", "docx", "pdf", "csv", "json", "txt", "png", "svg"]
    buf = io.BytesIO()
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in project.name)
    steps = len(parts); k = 0

    def tick(msg):
        nonlocal k
        k += 1
        if progress:
            progress(min(1.0, k / (steps + 1)), msg)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if "xlsx" in parts:
            z.writestr(f"{safe}/{safe}.xlsx", build_excel(project)); tick("Excel")
        if "docx" in parts:
            z.writestr(f"{safe}/{safe}_report.docx", build_word(project, original_rgb, processed_rgb)); tick("Word")
        if "pdf" in parts:
            z.writestr(f"{safe}/{safe}_report.pdf", build_pdf(project, processed_rgb)); tick("PDF")
        if "csv" in parts:
            for n, b in all_csv(project).items():
                z.writestr(f"{safe}/csv/{n}", b)
            tick("CSV")
        if "json" in parts:
            z.writestr(f"{safe}/{safe}_project.json", project_json(project)); tick("JSON")
        if project.series:
            from exporters.series_exporter import series_zip
            z.writestr(f"{safe}/per_series_analysis.zip", series_zip(project, original_rgb, processed_rgb)); tick("Per-series")
        if "txt" in parts:
            z.writestr(f"{safe}/{safe}_summary.txt", text_summary(project).encode("utf-8")); tick("TXT")
        if "png" in parts or "svg" in parts:
            figs = ce.all_figures(project, processed_rgb)
            for n, f in figs.items():
                if "png" in parts:
                    f.savefig(b := io.BytesIO(), format="png", bbox_inches="tight", dpi=150)
                    z.writestr(f"{safe}/figures/{n}.png", b.getvalue())
                if "svg" in parts and n != "overlay":
                    f.savefig(b := io.BytesIO(), format="svg", bbox_inches="tight")
                    z.writestr(f"{safe}/figures/{n}.svg", b.getvalue())
                import matplotlib.pyplot as plt
                plt.close(f)
            tick("Figures")
    return buf.getvalue()
