"""Page 9 — Reports: generate and download Word/Excel/PDF/CSV/JSON/TXT/PNG/SVG/ZIP."""
from __future__ import annotations

from i18n import t  # noqa: E402

import streamlit as st

from config.settings import OUTPUT_DIR
from dashboard.components import state
from exporters import chart_exporter as ce
from exporters.csv_exporter import all_csv
from exporters.excel_exporter import build_excel
from exporters.json_exporter import load_project_json, project_json
from exporters.pdf_exporter import build_pdf
from exporters.word_exporter import build_word
from exporters.zip_exporter import build_zip, text_summary
from models.data_models import now_iso

MIME = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf", "zip": "application/zip", "json": "application/json", "txt": "text/plain",
        "csv": "text/csv", "png": "image/png", "svg": "image/svg+xml"}


def _store(p, kind, data, fname):
    d = OUTPUT_DIR / p.id
    d.mkdir(parents=True, exist_ok=True)
    (d / fname).write_bytes(data)
    state.manager().db.add_report(p.id, now_iso(), kind, str(d / fname))


def render():
    from i18n import t as _t
    c1, c2 = st.columns([4, 1])
    with c2:
        if st.button(_t("📦 گزارش ترکیبی چند پروژه"), use_container_width=True):
            st.session_state.page = "batch_reports"; st.rerun()
    st.header(t('📑 گزارش\u200cها و خروجی\u200cها'))
    with st.expander(t('📥 بارگذاری پروژه از JSON')):
        up = st.file_uploader(t('فایل JSON پروژه GraphInsight'), type=["json"], key="json_in")
        if up and st.button(t('بارگذاری')):
            try:
                q = load_project_json(up.getvalue())
                if state.manager().db.load_project(q.id):
                    import uuid
                    q.id = uuid.uuid4().hex[:12]
                state.manager().save(q, "import json")
                state.set_project(q, {})
                st.success(t('پروژه «{}» بارگذاری شد (تصویر در JSON ذخیره نمی\u200cشود؛ برای تصویر از ZIP پروژه استفاده کنید).', q.name))
            except Exception as e:  # noqa: BLE001
                st.error(str(e))
    if not state.require_project():
        return
    state.ensure_images()
    p = state.project()
    orig, proc = st.session_state.images.get("original"), state.working_image()
    if not p.calibrated:
        st.error(t('⚠️ محورها کالیبره نشدهاند؛ خروجیها فقط مختصات پیکسلی خواهند داشت. ابتدا در «پردازش تصویر ← کالیبراسیون» مقدار تیکها را وارد کنید (برای X: اولین تیک و گام، مثلاً 0 و 0.2).'))
    if not p.analysis.get("math"):
        st.info(t('برای گزارش کامل، ابتدا «تحلیل ریاضی» را اجرا کنید. خروجی داده\u200cها بدون تحلیل نیز ممکن است.'))
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in p.name)
    c = st.columns(4)
    jobs = [("xlsx", "📗 Excel", lambda: build_excel(p)), ("docx", "📘 Word", lambda: build_word(p, orig, proc)),
            ("pdf", "📕 PDF", lambda: build_pdf(p, proc)), ("json", "🧩 JSON", lambda: project_json(p)),
            ("txt", "📝 TXT", lambda: text_summary(p).encode("utf-8"))]
    for i, (ext, label, fn) in enumerate(jobs):
        with c[i % 4]:
            if st.button(t('ساخت {}', label), key=f"mk_{ext}", use_container_width=True):
                with st.spinner(t('در حال ساخت {}…', label)):
                    try:
                        st.session_state[f"out_{ext}"] = fn()
                        _store(p, ext, st.session_state[f"out_{ext}"], f"{safe}.{ext}")
                        p.add_log("export", f"{ext.upper()} generated"); state.manager().save(p)
                    except Exception as e:  # noqa: BLE001
                        st.error(t('خطا: {}', e))
            if st.session_state.get(f"out_{ext}"):
                st.download_button(t('⬇️ دانلود {}', ext.upper()), st.session_state[f"out_{ext}"], f"{safe}.{ext}", MIME[ext],
                                   key=f"dl_{ext}", use_container_width=True)
    with c[1]:
        csvs = all_csv(p)
        for n, b in list(csvs.items())[:6]:
            st.download_button(f"⬇️ {n}", b, n, "text/csv", key=f"csv_{n}", use_container_width=True)
    st.divider()
    st.subheader(t('📦 بسته کامل ZIP'))
    parts = st.multiselect(t('محتوا'), ["xlsx", "docx", "pdf", "csv", "json", "txt", "png", "svg"],
                           ["xlsx", "docx", "pdf", "csv", "json", "txt", "png", "svg"])
    if st.button(t('ساخت ZIP'), type="primary"):
        bar = st.progress(0.0)
        try:
            z = build_zip(p, orig, proc, parts, progress=lambda f, m: bar.progress(f, text=m))
            st.session_state.out_zip = z
            _store(p, "zip", z, f"{safe}_GraphInsight.zip")
        except Exception as e:  # noqa: BLE001
            st.error(t('خطا: {}', e))
    if st.session_state.get("out_zip"):
        st.download_button(t('⬇️ دانلود ZIP'), st.session_state.out_zip, f"{safe}_GraphInsight.zip", MIME["zip"])
    st.divider()
    st.subheader(t('تصاویر تحلیلی'))
    figs = ce.all_figures(p, proc)
    names = list(figs)
    pick = st.selectbox(t('نمودار'), names) if names else None
    for n in names:
        f = figs[n]
        if n == pick:
            png = ce.to_bytes(f, "png")
            st.image(png, use_container_width=True)
            a, b = st.columns(2)
            a.download_button("PNG", png, f"{safe}_{n}.png", MIME["png"])
        else:
            import matplotlib.pyplot as plt
            plt.close(f)
    if pick:
        b.download_button("SVG", ce.to_bytes(ce.all_figures(p, proc)[pick], "svg"), f"{safe}_{pick}.svg", MIME["svg"])
    st.subheader(t('گزارش\u200cهای ساخته\u200cشده'))
    import pandas as pd
    st.dataframe(pd.DataFrame(state.manager().db.list_reports(p.id)), use_container_width=True, hide_index=True)
