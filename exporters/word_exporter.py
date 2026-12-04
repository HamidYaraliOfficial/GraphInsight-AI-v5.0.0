"""Word (DOCX) scientific report: title page, metadata, figures, tables, equations,
mathematical/statistical analysis, interpretation, limitations. Bilingual headings."""
from __future__ import annotations

import io
import math

import numpy as np
from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from analysis.scientific_interpretation import interpret
from config.constants import DIGITIZED_DATA_CAVEAT, DIGITIZED_DATA_CAVEAT_FA, FIT_CAVEAT, FIT_CAVEAT_FA, SOURCE_LABELS
from config.settings import APP_NAME, AUTHOR_EN, AUTHOR_FA, VERSION
from exporters import chart_exporter as ce
from exporters._common import calibration_summary, metadata_rows

NAVY = RGBColor(0x1F, 0x3A, 0x5F)


def _g(v, d=5):
    if v is None:
        return "—"
    if isinstance(v, (float, np.floating)):
        return "—" if not math.isfinite(float(v)) else f"{float(v):.{d}g}"
    return str(v)


def _rtl(p):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement("w:bidi"); b.set(qn("w:val"), "1"); pPr.append(b)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for r in p.runs:
        rPr = r._r.get_or_add_rPr()
        rtl = OxmlElement("w:rtl"); rtl.set(qn("w:val"), "1"); rPr.append(rtl)
    return p


def _fa(doc, text, size=10.5, bold=False, color=None):
    p = doc.add_paragraph()
    r = p.add_run(text); r.font.size = Pt(size); r.bold = bold
    r.font.name = "Vazirmatn"
    r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), "Tahoma")
    if color:
        r.font.color.rgb = color
    return _rtl(p)


def _shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor)
    tcPr.append(sh)


def _table(doc, header, rows, widths=None, font=8):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]; c.text = ""
        r = c.paragraphs[0].add_run(str(h)); r.bold = True; r.font.size = Pt(font); r.font.color.rgb = RGBColor(255, 255, 255)
        _shade(c, "1F3A5F")
    for row in rows:
        cells = t.add_row().cells
        for j, v in enumerate(row):
            cells[j].text = ""
            r = cells[j].paragraphs[0].add_run(_g(v) if not isinstance(v, str) else v); r.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for j, wd in enumerate(widths):
                row.cells[j].width = Cm(wd)
    doc.add_paragraph()
    return t


def _fig(doc, fig, width_cm=16, caption=None):
    png = ce.to_bytes(fig, "png")
    doc.add_picture(io.BytesIO(png), width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if caption:
        p = doc.add_paragraph(caption); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].italic = True; p.runs[0].font.size = Pt(9)


def build_word(project, original_rgb=None, processed_rgb=None, max_rows_per_series: int = 60) -> bytes:
    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(2)
    m = project.analysis.get("math", {})
    S = m.get("series", {})

    # Title page
    for _ in range(5):
        doc.add_paragraph()
    t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(APP_NAME); r.bold = True; r.font.size = Pt(32); r.font.color.rgb = NAVY
    t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("Scientific Chart Digitisation & Analysis Report"); r.font.size = Pt(16)
    p = _fa(doc, "گزارش علمی استخراج، دیجیتالی‌سازی و تحلیل نمودار", 15, True); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    for line in (f"Project: {project.name}", f"Source file: {project.image_meta.get('file_name')}",
                 f"Generated: {project.modified_at}", f"{APP_NAME} v{VERSION} — {AUTHOR_EN} ({AUTHOR_FA})",
                 "GitHub: https://github.com/HamidYaraliOfficial", "LinkedIn: https://www.linkedin.com/in/hamidyaraliofficial/"):
        q = doc.add_paragraph(line); q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    if not project.calibrated:
        w = doc.add_paragraph()
        r = w.add_run("⚠ AXES NOT CALIBRATED — values below are PIXEL coordinates only. Enter tick values in "
                      "'Image Processing → Axis calibration' and export again to obtain real X/Y data, equations and statistics.")
        r.bold = True; r.font.color.rgb = RGBColor(0xB4, 0x23, 0x18)
        _fa(doc, "⚠ محورها کالیبره نشدهاند؛ جداول زیر فقط مختصات پیکسلی است. مقادیر تیکها را در «پردازش تصویر ← کالیبراسیون محورها» "
                 "وارد و دوباره خروجی بگیرید.", 10.5, True, RGBColor(0xB4, 0x23, 0x18))
    # 1. image specs
    doc.add_heading("1. Image specification / مشخصات تصویر", 1)
    _table(doc, ["Field", "Value"], metadata_rows(project)[:10] + [
        ("Series", len(project.series)), ("Extracted points", project.total_points())], [5, 11], 9)
    if original_rgb is not None:
        from PIL import Image
        b = io.BytesIO(); Image.fromarray(original_rgb).save(b, "PNG")
        doc.add_picture(io.BytesIO(b.getvalue()), width=Cm(13))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c = doc.add_paragraph("Figure 1. Original image / تصویر اصلی"); c.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 2. chart info
    doc.add_heading("2. Chart information / اطلاعات نمودار", 1)
    _table(doc, ["Field", "Value"], metadata_rows(project)[9:18], [5, 11], 9)
    cs = calibration_summary(project)
    if cs:
        doc.add_heading("Axis calibration / کالیبراسیون محورها", 2)
        _table(doc, ["Axis", "Scale", "Ticks", "RMS (px)", "Max (px)", "Verified", "Source", "Notes"],
               [[c["axis"], c["scale"], c["ticks"], c["rms_px"], c["max_px"], "yes" if c["verified (≥3 ticks)"] else "no",
                 c["source"], c["notes"]] for c in cs], font=8)
    q = project.quality or {}
    if q:
        doc.add_heading("Quality assessment / ارزیابی کیفیت", 2)
        _table(doc, ["Component", "Score"], [[k, f"{v * 100:.0f}%"] for k, v in q["components"].items()] +
               [["OVERALL", f"{q['overall'] * 100:.0f}% (grade {q['grade']})"]], [8, 5], 9)

    # 3. numerical data
    doc.add_heading("3. Numerical data / اطلاعات عددی", 1)
    figs = ce.all_figures(project, processed_rgb)
    if "overlay" in figs:
        _fig(doc, figs.pop("overlay"), 15, "Figure 2. Extracted points overlaid on the analysed image (verification)")
    _fig(doc, figs.pop("reconstructed"), 16, "Figure 3. Chart reconstructed from extracted data")
    doc.add_paragraph("Point status legend: marker = real marker in image; reconstructed = sampled from drawn line "
                      "(not an original measurement); interpolated = gap bridge; manual = user entry; vector = exact PDF/SVG path.")
    for s in project.series:
        doc.add_heading(f"Series: {s.name}", 2)
        r_ = S.get(s.id, {})
        e = r_.get("extrema")
        if e:
            _table(doc, ["Feature", "x", "y"], [["Start", e["start"]["x"], e["start"]["y"]], ["End", e["end"]["x"], e["end"]["y"]],
                                              ["Global max", e["global_max"]["x"], e["global_max"]["y"]],
                                              ["Global min", e["global_min"]["x"], e["global_min"]["y"]]] +
                   [["Local max", p["x"], p["y"]] for p in e["local_maxima"][:6]] +
                   [["Local min", p["x"], p["y"]] for p in e["local_minima"][:6]], [5, 5, 5], 9)
        cal = project.calibrated
        pts = sorted([p for p in s.points if (p.x if cal else p.px) is not None], key=lambda p: (p.x if cal else p.px))
        step = max(1, math.ceil(len(pts) / max_rows_per_series))
        sel = pts[::step]
        shown = f"every {step}. point" if step > 1 else "all points"
        doc.add_paragraph(f"{len(pts)} points ({shown}; the complete table is in the Excel/CSV export). "
                          f"Series confidence {s.confidence * 100:.0f}%.")
        if cal:
            _table(doc, ["#", "x", "y", "status", "conf."], [[p.index, p.x, p.y, p.status, f"{p.confidence:.2f}"] for p in sel],
                   [1.5, 3.5, 3.5, 3.5, 2], 7.5)
        else:
            _table(doc, ["#", "pixel x", "pixel y", "status", "conf."],
                   [[p.index, p.px, p.py, p.status, f"{p.confidence:.2f}"] for p in sel], [1.5, 3.5, 3.5, 3.5, 2], 7.5)
        for w in s.warnings:
            doc.add_paragraph(f"⚠ {w}")

    # 4. mathematical analysis
    if S:
        doc.add_heading("4. Mathematical analysis / تحلیل ریاضی", 1)
        doc.add_paragraph(FIT_CAVEAT); _fa(doc, FIT_CAVEAT_FA, 9.5, color=RGBColor(0x9C, 0, 6))
        for sid, r_ in S.items():
            if "error" in r_:
                continue
            doc.add_heading(f"{r_['name']}", 2)
            ranked = r_["fits"].get("ranked", [])[:6]
            _table(doc, ["Model", "k", "R²", "adj R²", "RMSE", "MAE", "AICc", "BIC", "CV-RMSE"],
                   [[f["label"] + (" ★" if f["model"] == r_["fits"]["best"] else ""), f["metrics"]["k"], f["metrics"]["R2"],
                     f["metrics"]["adj_R2"], f["metrics"]["RMSE"], f["metrics"]["MAE"], f["metrics"]["AICc"], f["metrics"]["BIC"],
                     f["metrics"].get("CV_RMSE")] for f in ranked], font=7.5)
            best = next((f for f in ranked if f["model"] == r_["fits"]["best"]), None)
            if best:
                doc.add_paragraph().add_run("Selected model: ").bold = True
                doc.paragraphs[-1].add_run(best["equation"])
                doc.add_paragraph(f"LaTeX: {best['latex']}")
                doc.add_paragraph(f"Python: {best['python']}")
                doc.add_paragraph(f"Excel: {best['excel']}")
                doc.add_paragraph(f"Valid range: x ∈ [{_g(best['domain'][0])}, {_g(best['domain'][1])}]; method: {best['method']}; "
                                  f"n = {best['n_points']}.")
                doc.add_paragraph(r_["fits"].get("selection_reason") or "")
                _table(doc, ["Parameter", "Estimate", "Std. error", "CI95"],
                       [[k, v, best["param_se"].get(k), f"[{_g(best['ci95'].get(k, [None])[0])}, {_g(best['ci95'].get(k, [None, None])[1])}]"]
                        for k, v in best["params"].items()], font=8)
                for w in best["warnings"]:
                    doc.add_paragraph(f"⚠ {w}")
            pw = r_["fits"].get("piecewise") or {}
            if pw.get("equation"):
                doc.add_paragraph(f"Piecewise linear alternative: {pw['equation']} (R² = {_g(pw['metrics']['R2'])})")
            safe = "".join(ch if ch.isalnum() else "_" for ch in r_["name"])
            if f"fit_{safe}" in figs:
                _fig(doc, figs.pop(f"fit_{safe}"), 15, f"Fit and residuals — {r_['name']}")
            d = r_["derivatives"]; i = r_["integral"]
            _table(doc, ["Quantity", "Value"], [
                ["Max slope (x)", f"{_g(d.get('max_slope', {}).get('value'))} (x = {_g(d.get('max_slope', {}).get('x'))})"],
                ["Min slope (x)", f"{_g(d.get('min_slope', {}).get('value'))} (x = {_g(d.get('min_slope', {}).get('x'))})"],
                ["Initial slope", _g(d.get("initial_slope"))], ["Mean rate of change", _g(d.get("mean_rate_of_change"))],
                ["Monotonicity", d.get("monotonicity", "—")], ["Inflection points (indicative)", str(len(d.get("inflection_points", [])))],
                ["∫ y dx (trapezoidal)", _g(i.get("trapezoidal"))], ["∫ y dx (Simpson)", _g(i.get("simpson"))],
                ["Plateaus", str(len(r_.get("plateaus", [])))]], [6, 10], 8.5)
            if f"derivative_{safe}" in figs:
                _fig(doc, figs.pop(f"derivative_{safe}"), 14, f"First derivative — {r_['name']}")
            doc.add_paragraph(d.get("limitations", ""))

    # 5. statistics
    if S:
        doc.add_heading("5. Statistical analysis / تحلیل آماری", 1)
        rows = []
        for sid, r_ in S.items():
            if "error" in r_:
                continue
            y = r_["statistics"]["y"]; xy = r_["statistics"]["xy"]
            rows.append([r_["name"], y["n"], y["mean"], y["median"], y["std"], y["variance"], y["min"], y["max"],
                         (xy["pearson"] or {}).get("r"), (xy["spearman"] or {}).get("rho")])
        _table(doc, ["Series", "n", "mean y", "median y", "SD y", "var y", "min", "max", "Pearson r", "Spearman ρ"], rows, font=7.5)
        doc.add_paragraph(DIGITIZED_DATA_CAVEAT); _fa(doc, DIGITIZED_DATA_CAVEAT_FA, 9.5)
        comp = m.get("comparisons", {})
        if comp.get("pairwise"):
            doc.add_heading("Comparison of series / مقایسه سری‌ها", 2)
            _table(doc, ["A", "B", "common x range", "mean Δy", "RMS Δy", "max |Δy|", "x@max", "shape sim."],
                   [[c["a"], c["b"], f"[{_g(c['x_range'][0], 4)}, {_g(c['x_range'][1], 4)}]", c["mean_difference"], c["rms_difference"],
                     c["max_abs_difference"], c["x_at_max_difference"], c["shape_similarity"]] for c in comp["pairwise"] if "error" not in c], font=7.5)
            if "comparison" in figs:
                _fig(doc, figs.pop("comparison"), 16, "Comparison of measurable features")
            inter = [[it["a"], it["b"], ", ".join(f"({_g(p['x'], 4)}, {_g(p['y'], 4)})" for p in it["points"][:6]) or "none"]
                     for it in comp.get("intersections", [])]
            _table(doc, ["A", "B", "Intersections (x, y)"], inter, font=8)

    # 6. interpretation
    doc.add_heading("6. Scientific interpretation / تحلیل علمی", 1)
    it = interpret(project)
    for line in it["en"]:
        doc.add_paragraph(line)
    doc.add_heading("تفسیر به زبان فارسی", 2)
    for line in it["fa"]:
        _fa(doc, line)
    doc.add_heading("Data provenance / منشأ داده‌ها", 2)
    for k, v in SOURCE_LABELS.items():
        doc.add_paragraph(v, style="List Bullet")
    doc.add_heading("Limitations / محدودیت‌ها", 2)
    for t_ in ["Raster digitisation precision is limited to a fraction of the line width and by axis-calibration residuals.",
               "Points sampled along a line are reconstructions, not the original experimental measurements.",
               "Fitted equations are empirical; they are not physical laws and are valid only inside the extracted x range.",
               "Overlapping, hidden or legend-covered parts of curves cannot be recovered and are reported as gaps.",
               "Axis titles/units absent from the image are reported as unknown — never guessed."]:
        doc.add_paragraph(t_, style="List Bullet")
    for f in figs.values():
        import matplotlib.pyplot as plt
        plt.close(f)
    b = io.BytesIO(); doc.save(b)
    return b.getvalue()
