"""Page 5 — Data Explorer: search, filter, sort, column selection, edit, copy, download."""
from __future__ import annotations

from i18n import t  # noqa: E402

import pandas as pd
import streamlit as st

from config.constants import SOURCE_MANUAL, STATUS_MANUAL
from dashboard.components import state
from exporters._common import points_frame
from exporters.excel_exporter import build_excel


def render():
    if not state.require_project():
        return
    p = state.project()
    st.header(t('🗂️ کاوش داده\u200cها'))
    df = points_frame(p)
    if df.empty:
        st.info(t('داده\u200cای وجود ندارد.'))
        return
    c1, c2, c3, c4 = st.columns(4)
    q = c1.text_input(t('🔍 جست\u200cوجو'), "")
    ser = c2.multiselect(t('سری'), sorted(df.series.unique()), default=list(df.series.unique()))
    stt = c3.multiselect(t('وضعیت نقطه'), sorted(df.status.unique()), default=list(df.status.unique()))
    mc = c4.slider(t('حداقل اطمینان'), 0.0, 1.0, 0.0, 0.05)
    cols = st.multiselect(t('ستون\u200cها'), list(df.columns), default=["series", "index", "x", "y", "pixel_x", "pixel_y", "confidence", "status", "source"])
    f = df[df.series.isin(ser) & df.status.isin(stt) & (df.confidence >= mc)]
    if q:
        f = f[f.astype(str).apply(lambda r: r.str.contains(q, case=False, regex=False)).any(axis=1)]
    st.caption(t('{} از {} ردیف — روی سرستون\u200cها کلیک کنید تا مرتب شود.', len(f), len(df)))
    edit = st.toggle(t('ویرایش سلول\u200cها (x و y)'))
    if edit:
        ed = st.data_editor(f[cols], use_container_width=True, height=520, disabled=[c for c in cols if c not in ("x", "y")],
                            key="explorer_edit")
        if st.button(t('✅ اعمال ویرایش\u200cها')) and {"series", "index", "x", "y"} <= set(cols):
            n = 0
            for r in ed.itertuples():
                s = next((s for s in p.series if s.name == r.series), None)
                if s and 0 < r.index <= len(s.points):
                    pt = s.points[int(r.index) - 1]
                    if pt.x != r.x or pt.y != r.y:
                        pt.x, pt.y, pt.status, pt.source, pt.method, pt.confidence = float(r.x), float(r.y), STATUS_MANUAL, SOURCE_MANUAL, "manual edit (explorer)", 1.0
                        n += 1
            p.recompute_values(); p.add_log("manual", f"Data explorer: {n} cells edited"); p.analysis.pop("math", None); state.save("explorer edit")
            st.success(t('{} نقطه ویرایش شد.', n)); st.rerun()
    else:
        st.dataframe(f[cols], use_container_width=True, height=520, hide_index=True)
    d1, d2, d3 = st.columns(3)
    d1.download_button("⬇️ CSV", f[cols].to_csv(index=False).encode("utf-8-sig"), f"{p.name}_data.csv", "text/csv")
    d2.download_button(t('⬇️ Excel (کامل)'), build_excel(p), f"{p.name}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    with d3.popover(t('📋 کپی داده\u200cها')):
        st.code(f[cols].to_csv(index=False, sep="\t"), language=None)
        st.caption(t('متن بالا (جداشده با Tab) را انتخاب و کپی کنید؛ مستقیماً در Excel قابل Paste است.'))
    if st.checkbox(t('نمایش جدول عریض (هر سری در یک ستون، بر اساس ترتیب نقاط)')):
        wide = pd.concat({n: g.reset_index(drop=True)[["x", "y"]] for n, g in df.groupby("series")}, axis=1)
        st.dataframe(wide, use_container_width=True)
