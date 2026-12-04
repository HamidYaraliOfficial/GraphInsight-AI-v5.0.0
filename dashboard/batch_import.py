"""Page — Multi-source import: any mix of images, PDFs and Word documents.
Extracts every chart-like figure from each document (named after that document +
figure caption), lets the user review/exclude candidates, then digitizes everything
and adds the resulting projects to the current batch for combined reporting."""
from __future__ import annotations

import streamlit as st

from i18n import t  # noqa: E402

from config.settings import ALLOWED_DOC_EXT, ALLOWED_EXT, MAX_UPLOAD_MB
from core.batch_pipeline import build_projects, ingest_sources
from dashboard.components import state, ui
from dashboard.upload import settings_form


def render():
    st.markdown(f"#### {t('🧩 ورود چندگانه: عکس، PDF و Word')}")
    st.caption(t("هر تعداد تصویر، مقاله PDF یا فایل Word را همزمان بدهید. تصاویر نمودار داخل مقالهها خودکار "
                "استخراج و با نام فایل و شماره شکل آن مقاله به عنوان پروژه جدید ساخته میشوند. "
                "فرمتهای مجاز: {} — حداکثر {} مگابایت برای هر فایل.",
                ", ".join(sorted(ALLOWED_EXT | ALLOWED_DOC_EXT)), MAX_UPLOAD_MB))
    files = st.file_uploader(t("فایلها را رها کنید (Drag & Drop)"), accept_multiple_files=True,
                             type=[e.strip(".") for e in (ALLOWED_EXT | ALLOWED_DOC_EXT)], key="batch_files")
    thr = st.slider(t("حساسیت تشخیص نمودار (امتیاز حداقل)"), 0.1, 0.8, 0.3, 0.05,
                    help=t("کمتر = تصاویر بیشتری به عنوان نمودار در نظر گرفته میشود (شامل موارد نامطمئن)"))
    if not files:
        if st.session_state.get("batch_projects"):
            _show_batch_summary()
        return
    raw = [(f.name, f.getvalue()) for f in files]
    if st.button(t("🔎 بررسی فایلها و استخراج تصاویر"), type="primary"):
        with st.spinner(t("در حال استخراج تصاویر از فایلها…")):
            try:
                docs, plain = ingest_sources(raw, chart_threshold=thr)
            except Exception as e:  # noqa: BLE001
                st.error(t("خطا: {}", e)); return
        st.session_state["batch_docs"] = docs
        st.session_state["batch_plain"] = plain
    docs = st.session_state.get("batch_docs")
    plain = st.session_state.get("batch_plain")
    if docs is None and plain is None:
        return
    for name, rgb, meta, vec in (plain or []):
        if rgb is None:
            st.error(t("خطا: {}", meta.get("error", name)))
        else:
            st.image(rgb, caption=f"{name} — {rgb.shape[1]}×{rgb.shape[0]}", width=260)
    selected_keys = []
    for da in (docs or []):
        with st.expander(f"📄 {da.filename}  —  {len(da.chart_images)}/{len(da.all_images)} "
                         + t("تصویر به عنوان نمودار تشخیص داده شد"), expanded=True):
            if da.tables:
                st.caption(t("{} جدول و {} کاراکتر متن هم از این فایل استخراج شد (در «استخراج هوشمند» قابل جستوجوست).",
                             len(da.tables), len(da.text)))
            if not da.all_images:
                st.info(t("هیچ تصویری در این فایل یافت نشد."))
                continue
            cols = st.columns(min(4, len(da.all_images)))
            for i, im in enumerate(da.all_images):
                with cols[i % len(cols)]:
                    st.image(im.rgb, use_container_width=True)
                    badge = ui.conf_badge(im.chart_score)
                    st.markdown(f"p{im.page} #{im.index} {badge}", unsafe_allow_html=True)
                    st.caption((im.caption or "—")[:70])
                    key = f"inc_{da.filename}_{im.page}_{im.index}"
                    use = st.checkbox(t("پردازش شود"), value=im.is_chart, key=key)
                    if use:
                        selected_keys.append((da, im))
    opt = settings_form("batch")
    n_sel = len(selected_keys) + sum(1 for _, rgb, _, _ in (plain or []) if rgb is not None)
    if st.button(t("🚀 شروع تحلیل خودکار ({} مورد)", n_sel), type="primary", disabled=n_sel == 0,
                use_container_width=True):
        for da in (docs or []):
            da.chart_images = [im for d2, im in selected_keys if d2 is da]
        bar = st.progress(0.0)
        new_projects = build_projects(state.manager(), docs or [], plain or [], opt,
                                      progress=lambda f, m: bar.progress(min(1.0, f), text=m))
        batch = st.session_state.get("batch_projects", [])
        batch += [p.id for p in new_projects]
        st.session_state["batch_projects"] = list(dict.fromkeys(batch))
        st.session_state["batch_docs"] = None
        st.session_state["batch_plain"] = None
        state.flash(t("{} پروژه ساخته و تحلیل شد و به مجموعه ترکیبی اضافه شد.", len(new_projects)))
        st.rerun()


def _show_batch_summary():
    ids = st.session_state.get("batch_projects", [])
    st.divider()
    st.markdown(f"#### {t('مجموعه فعلی برای خروجی ترکیبی')} ({len(ids)})")
    mgr = state.manager()
    keep = []
    for pid in ids:
        p = mgr.open(pid)
        if p is None:
            continue
        keep.append(pid)
        c1, c2, c3 = st.columns([5, 2, 1])
        c1.write(f"**{p.name}**" + (f"  ·  {p.image_meta.get('source_document')}" if p.image_meta.get("source_document") else ""))
        c2.write(ui.conf_badge(p.quality.get("overall", 0) if p.quality else 0), unsafe_allow_html=True) if False else \
            c2.markdown(ui.conf_badge(p.quality.get("overall", 0) if p.quality else 0), unsafe_allow_html=True)
        if c3.button("✕", key=f"rm_{pid}"):
            keep.remove(pid)
    if len(keep) != len(ids):
        st.session_state["batch_projects"] = keep
        st.rerun()
    cc1, cc2 = st.columns(2)
    if cc1.button(t("📑 برو به گزارش ترکیبی"), type="primary", use_container_width=True):
        st.session_state.page = "batch_reports"; st.rerun()
    if cc2.button(t("🗑️ خالی کردن مجموعه"), use_container_width=True):
        st.session_state["batch_projects"] = []; st.rerun()
