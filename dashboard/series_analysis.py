"""Page — Per-series analysis: every curve analysed independently with its own KPIs,
fit, derivative, integral, statistics, data table and downloads."""
from __future__ import annotations

from i18n import t  # noqa: E402

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from analysis.mathematical_analysis import analyze_project, evaluate_fit
from dashboard.components import state, ui
from exporters.csv_exporter import series_csv
from exporters.series_exporter import single_series_project
from exporters.word_exporter import build_word


def _g(v, d=4):
    try:
        return "—" if v is None or not np.isfinite(v) else f"{v:.{d}g}"
    except TypeError:
        return str(v)


def _series_figure(s, r, unit_x, unit_y):
    pts = sorted([q for q in s.points if q.x is not None and q.y is not None], key=lambda q: q.x)
    x = np.array([q.x for q in pts]); y = np.array([q.y for q in pts])
    fig = make_subplots(rows=2, cols=2, subplot_titles=(t('داده و مدل برتر'), t('باقیمانده مدل'), t('مشتق dy/dx'), t('انتگرال تجمعی')),
                        vertical_spacing=0.14, horizontal_spacing=0.08)
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers+lines", name=s.name, line=dict(color=s.color, width=2), marker=dict(size=4)), 1, 1)
    best = next((f for f in r["fits"]["ranked"] if f["model"] == r["fits"]["best"]), None)
    if best:
        xe = np.linspace(x.min(), x.max(), 400)
        fig.add_trace(go.Scatter(x=xe, y=evaluate_fit(best, xe), name=best["label"], line=dict(color="#111", dash="dash")), 1, 1)
        fig.add_trace(go.Scatter(x=x, y=y - evaluate_fit(best, x), mode="markers", marker=dict(size=4, color=s.color), name="residual"), 1, 2)
    e = r["extrema"]
    fig.add_trace(go.Scatter(x=[e["global_max"]["x"]], y=[e["global_max"]["y"]], mode="markers+text", text=["max"],
                             textposition="top center", marker=dict(size=11, symbol="star", color="#F04438"), name="max"), 1, 1)
    d = r["derivatives"]
    if "x" in d:
        fig.add_trace(go.Scatter(x=d["x"], y=d["dy_dx"], line=dict(color=s.color), name="dy/dx"), 2, 1)
    i = r["integral"]
    if "cumulative" in i:
        fig.add_trace(go.Scatter(x=i["cumulative_x"], y=i["cumulative"], fill="tozeroy", line=dict(color=s.color), name="∫"), 2, 2)
    fig.update_layout(height=640, showlegend=False, template=None, margin=dict(l=10, r=10, t=40, b=10))
    fig.update_xaxes(title_text=unit_x)
    return fig


def render():
    if not state.require_project():
        return
    p = state.project()
    st.header(t('🔬 تحلیل مستقل هر منحنی'))
    if not p.calibrated:
        st.error(t('محورها کالیبره نشدهاند؛ ابتدا در «پردازش تصویر» مقادیر تیکها را تأیید کنید.'))
        return
    if not p.analysis.get("math"):
        with st.spinner(t('در حال تحلیل همه منحنیها…')):
            analyze_project(p)
            state.save("auto analysis")
    m = p.analysis["math"]
    S = {sid: r for sid, r in m["series"].items() if "error" not in r and p.series_by_id(sid) is not None}
    if not S:
        st.error(t('هیچ منحنی قابل تحلیلی وجود ندارد.'))
        return
    c = p.chart
    ux = (c.x_label or "X") + (f" ({c.x_unit})" if c.x_unit else "")
    uy = c.y_unit or ""
    st.subheader(t('مقایسه خلاصه همه منحنیها'))
    rows = []
    for sid, r in S.items():
        best = next((f for f in r["fits"]["ranked"] if f["model"] == r["fits"]["best"]), None)
        rows.append({t('منحنی'): r["name"], t('نقاط'): r["n_points"], t('بیشینه Y'): r["extrema"]["global_max"]["y"],
                     t('X در بیشینه'): r["extrema"]["global_max"]["x"], t('Y انتهایی'): r["extrema"]["end"]["y"],
                     t('X انتهایی'): r["extrema"]["end"]["x"], t('بیشترین شیب'): r["derivatives"].get("max_slope", {}).get("value"),
                     t('شیب اولیه'): r["derivatives"].get("initial_slope"), t('مساحت زیر منحنی'): r["integral"].get("trapezoidal"),
                     t('میانگین Y'): r["statistics"]["y"]["mean"], t('انحراف معیار Y'): r["statistics"]["y"]["std"],
                     t('مدل برتر'): best["label"] if best else "—", "R²": best["metrics"]["R2"] if best else None,
                     t('اطمینان'): p.series_by_id(sid).confidence})
    df = pd.DataFrame(rows)
    st.dataframe(df.style.format(precision=4).background_gradient(subset=[t('بیشینه Y'), t('مساحت زیر منحنی')], cmap="Blues"),
                 use_container_width=True, hide_index=True)
    tabs = st.tabs([f"〰️ {r['name']}" for r in S.values()])
    for tab, (sid, r) in zip(tabs, S.items()):
        s = p.series_by_id(sid)
        with tab:
            e, d, i = r["extrema"], r["derivatives"], r["integral"]
            k = st.columns(6)
            ui.kpi(k[0], t('بیشینه {}', uy), _g(e["global_max"]["y"]))
            ui.kpi(k[1], t('X در بیشینه'), _g(e["global_max"]["x"]))
            ui.kpi(k[2], t('بیشترین شیب'), _g(d.get("max_slope", {}).get("value")))
            ui.kpi(k[3], t('مساحت زیر منحنی'), _g(i.get("trapezoidal")))
            ui.kpi(k[4], t('تعداد نقاط'), r["n_points"])
            ui.kpi(k[5], t('اطمینان'), f"{s.confidence * 100:.0f}%")
            if r.get("warning"):
                st.warning(r["warning"])
            for w in s.warnings:
                st.caption(f"⚠️ {w}")
            st.plotly_chart(_series_figure(s, r, ux, uy), use_container_width=True, key=f"sf_{sid}")
            a, b = st.columns(2)
            with a:
                st.markdown(t('**نقاط مشخصه**'))
                pts = [[t('شروع'), e["start"]["x"], e["start"]["y"]], [t('پایان'), e["end"]["x"], e["end"]["y"]],
                       [t('بیشینه'), e["global_max"]["x"], e["global_max"]["y"]], [t('کمینه'), e["global_min"]["x"], e["global_min"]["y"]]]
                pts += [[t('بیشینه محلی'), q["x"], q["y"]] for q in e["local_maxima"]]
                pts += [[t('نقطه عطف'), q["x"], q["y"]] for q in d.get("inflection_points", [])]
                st.dataframe(pd.DataFrame(pts, columns=[t('نوع'), "x", "y"]), hide_index=True, use_container_width=True)
            with b:
                st.markdown(t('**مدلهای برازششده**'))
                st.dataframe(pd.DataFrame([{t('مدل'): f["label"] + (" ★" if f["model"] == r["fits"]["best"] else ""),
                                            "R²": f["metrics"]["R2"], "RMSE": f["metrics"]["RMSE"], "AICc": f["metrics"]["AICc"]}
                                           for f in r["fits"]["ranked"][:8]]), hide_index=True, use_container_width=True)
            best = next((f for f in r["fits"]["ranked"] if f["model"] == r["fits"]["best"]), None)
            if best:
                st.latex(best["latex"])
                st.code(best["equation"], language=None)
            st.markdown(t('**جدول کامل نقاط این منحنی**'))
            tbl = pd.DataFrame([{"#": q.index, "x": q.x, "y": q.y, t('وضعیت'): q.status, t('اطمینان'): q.confidence}
                                for q in sorted(s.points, key=lambda q: q.x if q.x is not None else 0)])
            st.dataframe(tbl, hide_index=True, use_container_width=True, height=260)
            d1, d2 = st.columns(2)
            d1.download_button(t('⬇️ CSV این منحنی'), series_csv(p, s), f"{s.name}.csv", "text/csv", key=f"c_{sid}")
            if d2.button(t('📘 ساخت گزارش Word این منحنی'), key=f"w_{sid}"):
                q = single_series_project(p, sid)
                st.session_state[f"sw_{sid}"] = build_word(q, st.session_state.images.get("original"), state.working_image(), 200)
            if st.session_state.get(f"sw_{sid}"):
                d2.download_button(t('⬇️ دانلود Word'), st.session_state[f"sw_{sid}"], f"{s.name}_report.docx",
                                   "application/vnd.openxmlformats-officedocument.wordprocessingml.document", key=f"dw_{sid}")
