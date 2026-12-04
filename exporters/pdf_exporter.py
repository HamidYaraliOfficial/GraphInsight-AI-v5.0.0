"""PDF report via ReportLab (English, with figures and key tables). Persian text in PDF
needs shaping; the bilingual full report is the Word export."""
from __future__ import annotations

import io
import math

import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from analysis.scientific_interpretation import interpret
from config.constants import DIGITIZED_DATA_CAVEAT, FIT_CAVEAT
from config.settings import APP_NAME, AUTHOR_EN, VERSION
from exporters import chart_exporter as ce
from exporters._common import calibration_summary, metadata_rows


def _g(v, d=5):
    if v is None:
        return "-"
    if isinstance(v, (float, np.floating)):
        return "-" if not math.isfinite(float(v)) else f"{float(v):.{d}g}"
    return str(v)


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _tbl(rows, widths=None, fs=7.5):
    t = Table([[Paragraph(_esc(_g(c) if not isinstance(c, str) else c), _cell(fs)) for c in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FC")]),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


_ST = getSampleStyleSheet()
_FA_FONT = None


def _register_fa_font():
    """Register Vazirmatn (assets/fonts) for Persian text; returns font name or None."""
    global _FA_FONT
    if _FA_FONT is not None:
        return _FA_FONT or None
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from config.settings import ASSETS_DIR
    try:
        pdfmetrics.registerFont(TTFont("Vazirmatn", str(ASSETS_DIR / "fonts" / "Vazirmatn-Regular.ttf")))
        pdfmetrics.registerFont(TTFont("Vazirmatn-Bold", str(ASSETS_DIR / "fonts" / "Vazirmatn-Bold.ttf")))
        _FA_FONT = "Vazirmatn"
    except Exception:  # noqa: BLE001
        _FA_FONT = ""
    return _FA_FONT or None


def _fa_style(size=10, bold=False):
    from reportlab.lib.enums import TA_RIGHT
    f = _register_fa_font()
    st = _ST["BodyText"].clone(f"fa{size}{bold}")
    if f:
        st.fontName = "Vazirmatn-Bold" if bold else "Vazirmatn"
    st.fontSize = size; st.leading = size * 1.7; st.alignment = TA_RIGHT
    return st


def _fa_par(text, size=10, bold=False):
    """Persian paragraph: shaped + visually ordered line by line (ReportLab has no bidi)."""
    from core.fa_text import fa
    from reportlab.pdfbase.pdfmetrics import stringWidth
    st = _fa_style(size, bold)
    maxw = 17.5 * cm
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if stringWidth(fa(t), st.fontName, size) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return Paragraph("<br/>".join(_esc(fa(l)) for l in lines), st)


def _cell(fs):
    s = _ST["BodyText"].clone("c"); s.fontSize = fs; s.leading = fs + 2
    return s


def _img(fig, w=16 * cm):
    png = ce.to_bytes(fig, "png")
    from PIL import Image
    im = Image.open(io.BytesIO(png))
    h = w * im.height / im.width
    return RLImage(io.BytesIO(png), width=w, height=h)


def build_pdf(project, processed_rgb=None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                            title=f"{APP_NAME} report — {project.name}", author=AUTHOR_EN)
    H1, H2, P = _ST["Title"], _ST["Heading2"], _ST["BodyText"]
    el = [Paragraph(APP_NAME, H1), Paragraph("Scientific Chart Digitisation &amp; Analysis Report", _ST["Heading3"])]
    if _register_fa_font():
        el.append(_fa_par("گزارش علمی استخراج، دیجیتالیسازی و تحلیل نمودار — سازنده: حمید یارعلی", 12, True))
    el += [
          Paragraph(_esc(f"Project: {project.name} — {project.modified_at} — v{VERSION} — {AUTHOR_EN}"), P), Spacer(1, 10)]
    el += [Paragraph("1. Image &amp; chart information", H2), _tbl([["Field", "Value"]] + [list(r) for r in metadata_rows(project)], [5 * cm, 12 * cm])]
    cs = calibration_summary(project)
    if cs:
        el += [Spacer(1, 6), Paragraph("Axis calibration", H2),
               _tbl([["Axis", "Scale", "Ticks", "RMS px", "Max px", "Source", "Notes"]] +
                    [[c["axis"], c["scale"], c["ticks"], c["rms_px"], c["max_px"], c["source"], c["notes"]] for c in cs])]
    if project.quality:
        q = project.quality
        el += [Spacer(1, 6), Paragraph(f"Quality assessment: {q['overall'] * 100:.0f}% (grade {q['grade']})", H2),
               _tbl([["Component", "Score"]] + [[k, f"{v * 100:.0f}%"] for k, v in q["components"].items()], [8 * cm, 4 * cm])]
    figs = ce.all_figures(project, processed_rgb)
    el += [PageBreak(), Paragraph("2. Reconstructed chart", H2), _img(figs.pop("reconstructed"))]
    if "overlay" in figs:
        el += [Spacer(1, 6), _img(figs.pop("overlay"), 13 * cm)]
    S = project.analysis.get("math", {}).get("series", {})
    if S:
        el += [PageBreak(), Paragraph("3. Mathematical analysis", H2), Paragraph(_esc(FIT_CAVEAT), P)]
        for sid, r in S.items():
            if "error" in r:
                continue
            el.append(Paragraph(_esc(r["name"]), _ST["Heading3"]))
            el.append(_tbl([["Model", "k", "R2", "RMSE", "AICc", "BIC", "Equation"]] +
                           [[f["label"] + (" *" if f["model"] == r["fits"]["best"] else ""), f["metrics"]["k"], f["metrics"]["R2"],
                             f["metrics"]["RMSE"], f["metrics"]["AICc"], f["metrics"]["BIC"], f["equation"]] for f in r["fits"]["ranked"][:5]],
                           [3.3 * cm, .8 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 6.5 * cm], 7))
            e, d, i = r["extrema"], r["derivatives"], r["integral"]
            el.append(Paragraph(_esc(f"Start ({_g(e['start']['x'])}, {_g(e['start']['y'])}); end ({_g(e['end']['x'])}, {_g(e['end']['y'])}); "
                                     f"max {_g(e['global_max']['y'])} at x={_g(e['global_max']['x'])}; max slope {_g(d.get('max_slope', {}).get('value'))}; "
                                     f"AUC (trap.) {_g(i.get('trapezoidal'))}; monotonicity {d.get('monotonicity')}."), P))
            safe = "".join(ch if ch.isalnum() else "_" for ch in r["name"])
            if f"fit_{safe}" in figs:
                el.append(_img(figs.pop(f"fit_{safe}"), 14 * cm))
        el += [Paragraph("4. Statistics", H2), Paragraph(_esc(DIGITIZED_DATA_CAVEAT), P)]
        el.append(_tbl([["Series", "n", "mean y", "median y", "SD y", "min", "max", "Pearson r"]] +
                       [[r["name"], r["statistics"]["y"]["n"], r["statistics"]["y"]["mean"], r["statistics"]["y"]["median"],
                         r["statistics"]["y"]["std"], r["statistics"]["y"]["min"], r["statistics"]["y"]["max"],
                         (r["statistics"]["xy"]["pearson"] or {}).get("r")] for r in S.values() if "error" not in r]))
        if "comparison" in figs:
            el += [Spacer(1, 6), _img(figs.pop("comparison"))]
    el += [PageBreak(), Paragraph("5. Scientific interpretation", H2)]
    it = interpret(project)
    for line in it["en"]:
        el.append(Paragraph(_esc(line), P))
    if _register_fa_font():
        from config.constants import DIGITIZED_DATA_CAVEAT_FA, FIT_CAVEAT_FA
        el += [PageBreak(), _fa_par("۶. تفسیر علمی به زبان فارسی", 15, True), Spacer(1, 6)]
        for line in it["fa"]:
            el += [_fa_par(line, 10), Spacer(1, 3)]
        el += [Spacer(1, 8), _fa_par("محدودیتها", 12, True), _fa_par(DIGITIZED_DATA_CAVEAT_FA, 9.5), _fa_par(FIT_CAVEAT_FA, 9.5)]
    import matplotlib.pyplot as plt
    for f in figs.values():
        plt.close(f)
    doc.build(el)
    return buf.getvalue()
