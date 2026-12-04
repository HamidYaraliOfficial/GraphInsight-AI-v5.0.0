"""Page — Combined Reports: export every project in the current batch together
(Excel / Word / PDF / CSV / JSON / ZIP) instead of one project at a time."""
from __future__ import annotations

import streamlit as st

from i18n import t  # noqa: E402

from dashboard.components import state, ui
from exporters import batch_exporter as be

MIME = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf", "zip": "application/zip", "json": "application/json", "csv": "text/csv"}


def render():
    st.markdown(f"#### {t('📦 گزارش ترکیبی چند پروژه')}")
    mgr = state.manager()
    all_rows = mgr.list()
    batch_ids = st.session_state.get("batch_projects", [])
    st.caption(t("هر چند پروژه (تصویر، نمودار یا شکل استخراجشده از مقاله) که میخواهید را انتخاب کنید تا یک "
                "خروجی واحد شامل همه آنها بسازید."))
    options = {r["id"]: f"{r['name']}  ({r['chart_type']}, {r['n_points']} pts)" for r in all_rows}
    chosen = st.multiselect(t("پروژههای این گزارش"), list(options), default=[i for i in batch_ids if i in options],
                            format_func=lambda i: options.get(i, i))
    if chosen != batch_ids:
        st.session_state["batch_projects"] = chosen
    if not chosen:
        st.info(t("هیچ پروژهای انتخاب نشده است. از «ورود چندگانه» یا لیست بالا چند پروژه انتخاب کنید."))
        return
    projects = [mgr.open(i) for i in chosen]
    projects = [p for p in projects if p is not None]
    uncal = [p.name for p in projects if not p.calibrated]
    if uncal:
        st.warning(t("⚠️ کالیبره نشده (فقط مختصات پیکسلی در خروجی خواهد بود): {}", "، ".join(uncal)))
    c = st.columns(4)
    ui.kpi(c[0], t("پروژهها"), len(projects))
    ui.kpi(c[1], t("سریهای داده"), sum(len(p.series) for p in projects))
    ui.kpi(c[2], t("نقاط"), sum(p.total_points() for p in projects))
    ui.kpi(c[3], t("کالیبرهشده"), f"{len(projects) - len(uncal)}/{len(projects)}")
    images = {p.id: {"original": state.manager().image(p.id, "original"), "processed": state.manager().image(p.id, "processed")}
             for p in projects}
    st.divider()
    jobs = [("xlsx", "📗 Excel ترکیبی", lambda: be.build_combined_excel(projects)),
            ("docx", "📘 Word ترکیبی", lambda: be.build_combined_word(projects, images)),
            ("pdf", "📕 PDF ترکیبی", lambda: be.build_combined_pdf(projects, images)),
            ("csv", "📄 CSV ترکیبی (همه نقاط)", lambda: be.combined_csv(projects)),
            ("json", "🧩 JSON ترکیبی", lambda: be.build_combined_json(projects))]
    cols = st.columns(len(jobs))
    for col, (ext, label, fn) in zip(cols, jobs):
        with col:
            if st.button(t("ساخت {}", label), key=f"mkc_{ext}", use_container_width=True):
                with st.spinner(t("در حال ساخت {}…", label)):
                    try:
                        st.session_state[f"cout_{ext}"] = fn()
                    except Exception as e:  # noqa: BLE001
                        st.error(t("خطا: {}", e))
            if st.session_state.get(f"cout_{ext}"):
                st.download_button(t("⬇️ دانلود {}", ext.upper()), st.session_state[f"cout_{ext}"],
                                   f"Combined_Report.{ext}", MIME[ext], key=f"dlc_{ext}", use_container_width=True)
    st.divider()
    st.markdown(f"##### {t('📦 بسته کامل ZIP (همه فرمتها + CSV هر سری + تصاویر تحلیلی)')}")
    parts = st.multiselect(t("محتوا"), ["xlsx", "docx", "pdf", "csv", "json", "figures"],
                           ["xlsx", "docx", "pdf", "csv", "json", "figures"], key="batch_zip_parts")
    if st.button(t("ساخت ZIP"), type="primary"):
        bar = st.progress(0.0)
        try:
            st.session_state["cout_zip"] = be.build_combined_zip(projects, images, parts,
                                                                  progress=lambda f, m: bar.progress(f, text=m))
        except Exception as e:  # noqa: BLE001
            st.error(t("خطا: {}", e))
    if st.session_state.get("cout_zip"):
        st.download_button(t("⬇️ دانلود ZIP"), st.session_state["cout_zip"], "Combined_Report.zip", MIME["zip"],
                           use_container_width=True)
