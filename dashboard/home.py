
"""Page 1 — Overview (hero, KPIs, active-project chart, comparison & quality, recent projects)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from i18n import t  # noqa: E402

from core.number_readers import available
from dashboard.components import plots, state, ui


def _comparison(p):
    summ = p.analysis.get("math", {}).get("summary", {})
    if not summ:
        return None
    names = list(summ)
    cols = {s.name: s.color for s in p.series}
    fig = go.Figure()
    for key, title in (("y_max", t("بیشینه Y")), ("auc", t("مساحت زیر منحنی")), ("max_slope", t("بیشترین شیب"))):
        fig.add_trace(go.Bar(name=title, x=names, y=[summ[n].get(key) or 0 for n in names],
                             marker_color=[cols.get(n, "#888") for n in names], visible=key == "y_max"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), showlegend=False,
                      updatemenus=[dict(type="buttons", direction="right", x=0.5, xanchor="center", y=1.18, showactive=True,
                                        buttons=[dict(label=tr.name, method="update",
                                                      args=[{"visible": [j == i for j in range(3)]}]) for i, tr in enumerate(fig.data)])])
    return fig


def render():
    ui.hero("GraphInsight AI", t("تبدیل تصویر نمودار علمی به داده عددی، معادله، تحلیل آماری و گزارش پژوهشی"))
    s = state.manager().db.stats()
    c = st.columns(6)
    for col, (lab, val) in zip(c, [(t("پروژهها"), s["projects"]), (t("تصاویر پردازششده"), s["images"]),
                                   (t("نمودارهای شناساییشده"), s["charts"]), (t("سریهای داده"), s["series"]),
                                   (t("نقاط استخراجشده"), f"{s['points']:,}"), (t("معادلات برازششده"), s["fits"])]):
        ui.kpi(col, lab, val)
    p = state.project()
    if p and p.calibrated and p.total_points():
        a, b = st.columns([1.9, 1], gap="medium")
        with a:
            with st.container(border=True):
                st.plotly_chart(plots.data_figure(p, "lines", height=470, title=t("پروژه فعال: {}", p.name)), use_container_width=True)
        with b:
            with st.container(border=True):
                fig = _comparison(p)
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)
                q = p.quality or {}
                ch = p.chart
                ui.card(f"{t('کیفیت کلی استخراج')}: <b>{q.get('overall', 0) * 100:.0f}%</b> ({t('درجه: {}', q.get('grade', '—'))})<br>"
                        f"{t('کالیبراسیون')}: {'✅' if p.calibrated else '⚠️'}<br>"
                        f"X: {ch.x_label or t('نامشخص')} {f'({ch.x_unit})' if ch.x_unit else ''}<br>"
                        f"Y: {ch.y_label or t('نامشخص')} {f'({ch.y_unit})' if ch.y_unit else ''}")
                q1, q2 = st.columns(2)
                q1.button(t("🔬 تحلیل منحنیها"), use_container_width=True, type="primary",
                          on_click=lambda: st.session_state.update(page="series"))
                q2.button(t("📑 گزارشها"), use_container_width=True, on_click=lambda: st.session_state.update(page="reports"))
    elif p:
        ui.card(t("برای نمایش نمودار، کالیبراسیون را در «پردازش تصویر» کامل کنید."))
    left, right = st.columns([2, 1], gap="medium")
    with left:
        with st.container(border=True):
            st.markdown(f"#### {t('پروژههای اخیر')}")
            rows = state.manager().list()[:10]
            if rows:
                df = pd.DataFrame(rows)[["name", "chart_type", "n_series", "n_points", "n_fits", "modified_at"]]
                df.columns = [t("نام"), t("نوع نمودار"), t("سریها"), t("نقاط"), t("مدلها"), t("آخرین تغییر")]
                st.dataframe(df, use_container_width=True, hide_index=True)
                pick = st.selectbox(t("باز کردن پروژه"), [r["id"] for r in rows],
                                    format_func=lambda i: next(r["name"] for r in rows if r["id"] == i))
                if st.button(t("📂 باز کردن"), key="open_recent"):
                    q = state.manager().open(pick)
                    state.set_project(q, {})
                    state.ensure_images()
                    state.flash(t("پروژه «{}» باز شد.", q.name))
                    st.session_state.page = "series" if q.calibrated else "processing"
                    st.rerun()
            else:
                ui.card("📂 " + t("هنوز پروژهای وجود ندارد. از منوی «تحلیل جدید» شروع کنید."))
                st.button(t("🆕 تحلیل جدید"), type="primary", on_click=lambda: st.session_state.update(page="new"))
    with right:
        with st.container(border=True):
            st.markdown(f"#### {t('وضعیت سیستم')}")
            av = available()
            st.markdown(("✅ Tesseract OCR" if av.get("tesseract") else
                         t("✅ خواننده داخلی اعداد و برچسبها فعال است (بدون نیاز به Tesseract).<br><small>برای متنهای پیچیدهتر میتوانید Tesseract را نصب کنید.</small>")),
                        unsafe_allow_html=True)
            try:
                import cv2  # noqa: F401
                st.markdown(t("✅ OpenCV فعال است"))
            except Exception:  # noqa: BLE001
                st.markdown(t("ℹ️ OpenCV یافت نشد — الگوریتمهای داخلی NumPy استفاده میشوند."))
            try:
                import fitz  # noqa: F401
                st.markdown(t("✅ پشتیبانی PDF (PyMuPDF) فعال است"))
            except Exception:  # noqa: BLE001
                st.markdown(t("⚠️ PyMuPDF نصب نیست — ورود PDF غیرفعال است."))
