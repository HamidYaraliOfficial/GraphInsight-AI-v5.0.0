"""Page 8 — Visualization: rebuild original chart, styling, export PNG/SVG."""
from __future__ import annotations

from i18n import t  # noqa: E402

import streamlit as st

from dashboard.components import plots, state
from exporters import chart_exporter as ce


def render():
    if not state.require_project():
        return
    p = state.project()
    st.header(t('🎨 بازسازی و مصورسازی'))
    if not p.calibrated:
        st.warning(t('ابتدا کالیبراسیون را انجام دهید.'))
        return
    c = p.chart
    with st.expander(t('تنظیمات نمودار'), expanded=True):
        a1, a2, a3 = st.columns(3)
        title = a1.text_input(t('عنوان'), c.title or f"{p.name} — reconstructed")
        xl = a2.text_input(t('برچسب X'), (c.x_label or "X (unknown)") + (f" ({c.x_unit})" if c.x_unit else ""))
        yl = a3.text_input(t('برچسب Y'), (c.y_label or "Y") + (f" ({c.y_unit})" if c.y_unit else ""))
        b1, b2, b3, b4 = st.columns(4)
        mode = b1.selectbox(t('نوع رسم'), ["lines", "markers", "lines+markers"])
        lw = b2.slider(t('ضخامت خط'), 0.5, 6.0, 2.0)
        tmpl = b3.selectbox(t('قالب'), ["", "plotly_white", "simple_white", "plotly_dark", "ggplot2", "seaborn"])
        legend = b4.checkbox("Legend", True)
        cols = {}
        cc = st.columns(max(1, len(p.series)))
        for i, s in enumerate(p.series):
            cols[s.id] = cc[i].color_picker(s.name, s.color, key=f"vc_{s.id}")
        xs = [q.x for s in p.series for q in s.points if q.x is not None]
        ys = [q.y for s in p.series for q in s.points if q.y is not None]
        lim = st.checkbox(t('محدوده دستی محورها'))
        xlim = ylim = None
        if lim and xs:
            l1, l2, l3, l4 = st.columns(4)
            xlim = [l1.number_input("x min", value=float(min(xs))), l2.number_input("x max", value=float(max(xs)))]
            ylim = [l3.number_input("y min", value=float(min(ys))), l4.number_input("y max", value=float(max(ys)))]
    style = {"title": title, "xlabel": xl, "ylabel": yl, "lw": lw, "template": tmpl, "colors": cols, "xlim": xlim, "ylim": ylim}
    fig = plots.data_figure(p, mode, height=560, style=style)
    fig.update_layout(showlegend=legend)
    st.plotly_chart(fig, use_container_width=True)
    st.subheader(t('خروجی تصویر با کیفیت انتشار (Matplotlib)'))
    fmt = st.selectbox(t('فرمت'), ["png", "svg", "pdf"])
    mstyle = {"colors": {s.name: cols[s.id] for s in p.series}, "lw": lw, "legend": legend, "xlim": xlim, "ylim": ylim, "dpi": 200}
    f = ce.fig_reconstructed(p, title, mstyle)
    f.axes[0].set_xlabel(xl); f.axes[0].set_ylabel(yl)
    data = ce.to_bytes(f, fmt)
    st.download_button(t('⬇️ دانلود {}', fmt.upper()), data, f"{p.name}_reconstructed.{fmt}",
                       {"png": "image/png", "svg": "image/svg+xml", "pdf": "application/pdf"}[fmt])
    if state.working_image() is not None:
        with st.expander(t('نمایش نقاط استخراج\u200cشده روی تصویر (راستی\u200cآزمایی)')):
            st.image(ce.to_bytes(ce.fig_overlay(p, state.working_image())), use_container_width=True)
