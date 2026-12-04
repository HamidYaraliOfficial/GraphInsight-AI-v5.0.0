"""Page 4 — Chart Digitization: series list, rename/recolour, add/delete/edit points,
add series by colour, split series, sampling, noise removal, undo/redo."""
from __future__ import annotations

from i18n import t  # noqa: E402

import numpy as np
import pandas as pd
import streamlit as st

from analysis.data_cleaning import hampel
from config.constants import SOURCE_MANUAL, STATUS_LABELS_FA, STATUS_MANUAL
from core.pipeline import add_series_by_color, resample_all, split_series_at
from dashboard.components import plots, state, ui
from dashboard.upload import settings_form
from models.data_models import DataPoint


def undo_redo_bar():
    h = st.session_state.get("history")
    c1, c2, c3 = st.columns([1, 1, 6])
    if c1.button("↩️ Undo", disabled=not (h and h.can_undo)):
        q = h.undo()
        if q:
            st.session_state.project = q
            state.manager().save(q)
            st.rerun()
    if c2.button("↪️ Redo", disabled=not (h and h.can_redo)):
        q = h.redo()
        if q:
            st.session_state.project = q
            state.manager().save(q)
            st.rerun()
    if h:
        c3.caption(t('تاریخچه تغییرات: {} نسخه — موقعیت فعلی {}', len(h.ids), h.cursor + 1))


def render():
    if not state.require_project():
        return
    state.ensure_images()
    p = state.project()
    st.header(t('〰️ دیجیتالی\u200cسازی منحنی\u200cها'))
    undo_redo_bar()
    if not p.series:
        st.warning(t('هیچ سری داده\u200cای شناسایی نشد. از بخش «افزودن سری با انتخاب رنگ» استفاده کنید.'))
    if not p.calibrated:
        st.warning(t('محورها هنوز کالیبره نشده\u200cاند؛ مقادیر X/Y نقاط خالی است (فقط مختصات پیکسلی).'))
    img = state.working_image()
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(plots.image_figure(img, p, True, True, False, 520), use_container_width=True,
                        config={"scrollZoom": True})
        if p.calibrated:
            st.plotly_chart(plots.data_figure(p, "lines+markers", height=380), use_container_width=True)
    with right:
        st.subheader(t('سری\u200cهای داده'))
        for s in p.series:
            n_by = pd.Series([pt.status for pt in s.points]).value_counts().to_dict() if s.points else {}
            ui.card(t("<span style='color:{};font-size:1.3rem'>■</span> <b>{}</b> {}<br><small>رنگ {} — ضخامت {}px — {} نقطه — Marker: {}<br>", s.color, s.name, ui.conf_badge(s.confidence), s.color, s.line_thickness, len(s.points), len(s.markers))
                    + t('، ').join(f"{STATUS_LABELS_FA.get(k, k)}: {v}" for k, v in n_by.items()) + "</small>"
                    + "".join(f"<br><small>⚠️ {w}</small>" for w in s.warnings))
        if p.series:
            sid = st.selectbox(t('انتخاب سری برای ویرایش'), [s.id for s in p.series], format_func=lambda i: p.series_by_id(i).name)
            s = p.series_by_id(sid)
            with st.form(f"edit_{sid}"):
                nm = st.text_input(t('نام سری'), s.name)
                colr = st.color_picker(t('رنگ نمایشی'), s.color)
                yax = st.selectbox(t('محور عمودی'), ["y", "y2"], index=0 if s.y_axis == "y" else 1)
                vis = st.checkbox(t('نمایش/تحلیل'), s.visible)
                if st.form_submit_button(t('💾 ذخیره')):
                    s.name, s.color, s.y_axis, s.visible, s.name_source = nm, colr, yax, vis, "manual"
                    p.recompute_values()
                    p.add_log("manual", f"Series {sid} edited: name='{nm}', color={colr}, axis={yax}")
                    p.analysis.pop("math", None); state.save("edit series"); st.rerun()
            c1, c2 = st.columns(2)
            if c1.button(t('🗑️ حذف سری')):
                p.series = [q for q in p.series if q.id != sid]
                p.add_log("manual", f"Series '{s.name}' deleted"); p.analysis.pop("math", None); state.save("delete series"); st.rerun()
            with c2.popover(t('✂️ تقسیم سری')):
                xs = st.number_input(t('پیکسل x محل تقسیم'), 0.0, float(img.shape[1]), float(np.median([q.px for q in s.points if q.px] or [0])))
                if st.button(t('تقسیم')):
                    split_series_at(p, sid, xs); p.analysis.pop("math", None); state.save("split series"); st.rerun()
            with st.expander(t('🧹 حذف نویز / نقاط پرت')):
                k = st.slider(t('پنجره Hampel'), 3, 25, 7)
                thr = st.slider(t('آستانه (×MAD)'), 2.0, 6.0, 3.0)
                if st.button(t('شناسایی و حذف نقاط پرت')):
                    pts = [q for q in s.points if q.y is not None]
                    if len(pts) > 10:
                        fl = hampel(np.array([q.y for q in pts]), k, thr)
                        rm = {q.uid for q, f in zip(pts, fl) if f}
                        s.points = [q for q in s.points if q.uid not in rm]
                        p.recompute_values()
                        p.add_log("manual", f"{len(rm)} outliers removed from '{s.name}' (Hampel k={k}, t={thr})")
                        p.analysis.pop("math", None); state.save("remove outliers"); st.success(t('{} نقطه حذف شد.', len(rm))); st.rerun()
    st.divider()
    t1, t2, t3 = st.tabs([t('✏️ ویرایش نقاط'), t('🎨 افزودن سری با انتخاب رنگ'), t('🎚️ نمونه\u200cبرداری مجدد')])
    with t1:
        if p.series:
            s = p.series_by_id(sid)
            df = pd.DataFrame([{"uid": q.uid, "x": q.x, "y": q.y, "pixel_x": q.px, "pixel_y": q.py, "status": q.status,
                                "confidence": q.confidence, "delete": False} for q in s.points])
            st.caption(t('مقادیر X/Y را ویرایش کنید (نقطه به «ورود دستی» تغییر وضعیت می\u200cدهد)، ردیف اضافه کنید یا تیک «حذف» بزنید.'))
            ed = st.data_editor(df, num_rows="dynamic", use_container_width=True, key=f"pts_{sid}_{len(s.points)}",
                                disabled=["uid", "pixel_x", "pixel_y", "status", "confidence"], column_config={
                                    "x": st.column_config.NumberColumn(format="%.6g"), "y": st.column_config.NumberColumn(format="%.6g")})
            if st.button(t('✅ اعمال تغییرات نقاط'), type="primary"):
                old = {q.uid: q for q in s.points}
                new_pts, changed, added = [], 0, 0
                for r in ed.itertuples():
                    if getattr(r, "delete", False):
                        continue
                    uid = r.uid if isinstance(r.uid, str) else None
                    if uid and uid in old:
                        q = old[uid]
                        if (pd.notna(r.x) and q.x is not None and not np.isclose(r.x, q.x)) or (pd.notna(r.y) and q.y is not None and not np.isclose(r.y, q.y)):
                            q.x, q.y, q.status, q.source, q.method, q.confidence = float(r.x), float(r.y), STATUS_MANUAL, SOURCE_MANUAL, "manual edit", 1.0
                            changed += 1
                        new_pts.append(q)
                    elif pd.notna(r.x) and pd.notna(r.y):
                        new_pts.append(DataPoint(x=float(r.x), y=float(r.y), status=STATUS_MANUAL, source=SOURCE_MANUAL,
                                                 method="manual entry", confidence=1.0)); added += 1
                removed = len(old) - (len(new_pts) - added)
                s.points = sorted(new_pts, key=lambda q: (q.x if q.x is not None else 0))
                p.recompute_values()
                p.add_log("manual", f"'{s.name}': {changed} edited, {added} added, {removed} deleted")
                p.manual_edits.append({"series": s.name, "edited": changed, "added": added, "deleted": removed})
                p.analysis.pop("math", None); state.save("edit points"); st.rerun()
    with t2:
        st.caption(t('برای منحنی\u200cهای همرنگ، مبهم یا شناسایی\u200cنشده: رنگ را انتخاب کنید (از روی تصویر با ابزار Color picker مرورگر).'))
        c1, c2, c3 = st.columns(3)
        col = c1.color_picker(t('رنگ منحنی'), "#ff0000")
        tol = c2.slider(t('تلرانس رنگ (ΔE)'), 5.0, 60.0, 25.0)
        nm = c3.text_input(t('نام سری جدید'), "")
        r1, r2 = st.columns(2)
        xr0 = r1.number_input(t('شروع منحنی (پیکسل x) — اختیاری'), 0, img.shape[1], 0)
        xr1 = r2.number_input(t('پایان منحنی (پیکسل x) — اختیاری'), 0, img.shape[1], img.shape[1])
        if st.button(t('➕ افزودن سری')):
            try:
                add_series_by_color(img, p, col, tol, nm or None, st.session_state.opt,
                                    (xr0, xr1) if (xr0 > 0 or xr1 < img.shape[1]) else None)
                p.analysis.pop("math", None); state.save("add series by colour"); st.rerun()
            except ValueError as e:
                st.error(str(e))
    with t3:
        opt = settings_form("rs")
        if st.button(t('🎚️ نمونه\u200cبرداری مجدد همه سری\u200cها')):
            resample_all(p, opt, st.session_state.work)
            p.analysis.pop("math", None); state.save("resample"); st.success(t('{} نقطه', p.total_points())); st.rerun()
        st.caption(t('نمونه\u200cبرداری مجدد از مسیر مرکزی ذخیره\u200cشده انجام می\u200cشود؛ نقاط «ورود دستی» حفظ می\u200cشوند.'))
