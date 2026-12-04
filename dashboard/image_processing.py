"""Page 3 — Image Processing: original vs processed, plot area, axes, ticks, calibration,
chart type and labels. Zoom/pan via Plotly; crop and manual plot-area via numeric inputs."""
from __future__ import annotations

from i18n import t  # noqa: E402

import numpy as np
import pandas as pd
import streamlit as st

from core import axis_calibration as ac
from core.pipeline import analyze_image
from core.plot_area_detector import detect_grid_lines
from dashboard.components import plots, state, ui
from dashboard.upload import run_analysis, settings_form
from models.chart_types import label as type_label
from models.chart_types import options as type_options


def calibration_editor(p, axis: str, attr: str, ticks_px: list):
    cal = getattr(p, attr)
    ocr = (p.ticks.get("ocr") or {}).get(axis, [])
    ocr_map = {round(r[0], 1): r[1] for r in ocr}
    if cal.ref_points:
        rows = [{"pixel": float(r[0]), "value": float(r[1]), "use": True} for r in cal.ref_points]
    else:
        rows = [{"pixel": float(tk_), "value": ocr_map.get(round(tk_, 1), np.nan), "use": True} for tk_ in ticks_px]
    if not rows:
        rows = [{"pixel": np.nan, "value": np.nan, "use": True} for _ in range(3)]
    q1, q2 = st.columns(2)
    v0 = q1.text_input(t('{}: مقدار اولین تیک', axis.upper()), "", key=f"v0_{axis}_{p.id}",
                       help=t('برای X تیک چپ و برای Y تیک پایین. مثال: 0'))
    dv = q2.text_input(t('{}: گام بین تیکها', axis.upper()), "", key=f"dv_{axis}_{p.id}", help=t('مثال: 0.2 یا 10'))
    if v0.strip() and dv.strip():
        try:
            a0, d0 = float(v0), float(dv)
            order = sorted(range(len(rows)), key=lambda i: rows[i]["pixel"], reverse=(axis != "x"))
            for k, i in enumerate(order):
                rows[i]["value"] = a0 + k * d0
        except ValueError:
            st.error(t('عدد معتبر وارد کنید.'))
    st.markdown(t('**محور {}** ', axis.upper()) + (ui.badge(t('کالیبره'), "ok") if cal.ready else ui.badge(t('کالیبره نشده'), "bad")),
                unsafe_allow_html=True)
    if axis != "x":
        st.caption(t('پیکسل Y از بالای تصویر شمرده می\u200cشود (Y1 = بالاترین تیک).'))
    df = st.data_editor(pd.DataFrame(rows), num_rows="dynamic", key=f"cal_{axis}_{p.id}", use_container_width=True,
                        column_config={"pixel": st.column_config.NumberColumn(t('پیکسل'), format="%.2f"),
                                       "value": st.column_config.NumberColumn(t('مقدار واقعی'), format="%.6g"),
                                       "use": st.column_config.CheckboxColumn(t('استفاده'))})
    scale = st.selectbox(t('نوع مقیاس {}', axis.upper()), ["auto", "linear", "log10", "log2", "ln"], key=f"sc_{axis}_{p.id}",
                         index=0 if not cal.ready else ["auto", "linear", "log10", "log2", "ln"].index(cal.scale),
                         format_func=lambda s: {"auto": t('تشخیص خودکار'), "linear": t('خطی'), "log10": t('لگاریتمی log10'),
                                                "log2": "log2", "ln": t('لگاریتم طبیعی')}[s])
    reverse = st.checkbox(t('محور معکوس (Reversed)'), False, key=f"rev_{axis}_{p.id}",
                          help=t('فقط نمایشی؛ جهت محور از روی مقادیر تیک\u200cها خودکار محاسبه می\u200cشود.'))
    if cal.ready:
        st.caption(t('RMS = {}px, Max = {}px, تیک\u200cها = {} {}', format(cal.error_px, '.3f'), format(cal.max_error_px, '.3f'), len(cal.ref_points), '(تأییدشده با ≥۳ تیک)' if cal.verified else '(فقط ۲ تیک — قابل راستی‌آزمایی نیست)'))
        for n in cal.notes:
            st.warning(n)
    _ = reverse
    return df, scale


def render():
    if not state.require_project():
        return
    state.ensure_images()
    p = state.project()
    imgs = st.session_state.images
    orig, proc = imgs.get("original"), imgs.get("processed")
    st.header(t('🖼️ پردازش تصویر و کالیبراسیون'))
    if orig is None:
        st.error(t('تصویر پروژه یافت نشد.'))
        return
    t1, t2, t3, t4 = st.tabs([t('تصویر و محدوده نمودار'), t('کالیبراسیون محورها'), t('اطلاعات نمودار'), t('پیش\u200cپردازش مجدد')])
    with t1:
        c1, c2 = st.columns(2)
        with c1:
            st.caption(t('تصویر اصلی'))
            st.image(orig, use_container_width=True)
        with c2:
            st.caption(t('تصویر پردازش\u200cشده + محدوده نمودار (سبز)، محورها (قرمز)، تیک\u200cها (نارنجی)، نقاط استخراج\u200cشده'))
            img = proc if proc is not None else orig
            show = st.multiselect(t('لایه\u200cها'), [t('محدوده'), t('تیک\u200cها'), t('نقاط'), t('شبکه')], [t('محدوده'), t('تیک\u200cها'), t('نقاط')], key="layers")
            grid = detect_grid_lines(img, p.plot_area) if (t('شبکه') in show and p.plot_area) else None
            st.plotly_chart(plots.image_figure(img, p, t('محدوده') in show, t('نقاط') in show, t('تیک\u200cها') in show, 560, grid),
                            use_container_width=True, config={"scrollZoom": True, "displaylogo": False})
        a = p.plot_area or {"x0": 0, "y0": 0, "x1": img.shape[1] - 1, "y1": img.shape[0] - 1}
        st.markdown(t('**اصلاح دستی محدوده Plot Area (پیکسل تصویر پردازش\u200cشده)**  — اطمینان تشخیص: {}', ui.conf_badge(a.get('confidence', 0))), unsafe_allow_html=True)
        k = st.columns(6)
        x0 = k[0].number_input(t('x0 (چپ)'), 0, img.shape[1] - 1, int(a["x0"]))
        x1 = k[1].number_input(t('x1 (راست)'), 0, img.shape[1] - 1, int(a["x1"]))
        y0 = k[2].number_input(t('y0 (بالا)'), 0, img.shape[0] - 1, int(a["y0"]))
        y1 = k[3].number_input(t('y1 (پایین)'), 0, img.shape[0] - 1, int(a["y1"]))
        xa = k[4].number_input(t('y محور X'), 0, img.shape[0] - 1, int(a.get("x_axis_y") or y1 + 1))
        ya = k[5].number_input(t('x محور Y'), 0, img.shape[1] - 1, int(a.get("y_axis_x") or max(0, x0 - 1)))
        panels = p.settings.get("panels", [])
        pidx = None
        if len(panels) > 1:
            pidx = st.selectbox(t('پنل مورد تحلیل (نمودار چندپنلی)'), list(range(len(panels))), format_func=lambda i: t('پنل {}', i + 1))
        if st.button(t('🔁 اجرای مجدد استخراج با این محدوده'), type="primary"):
            manual = {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "x_axis_y": xa, "y_axis_x": ya}
            # re-run on the processed image without re-preprocessing (keep pixel frame)
            opt = st.session_state.opt
            from dataclasses import replace
            from core.image_preprocessor import PreprocessOptions
            opt2 = replace(opt, preprocess=PreprocessOptions(deskew=False, auto_upscale_min_side=0))
            work = analyze_image(img, p, opt2, manual_area=manual, panel_index=pidx)
            st.session_state.work = work
            st.session_state.images["processed"] = work["processed"]
            p.add_log("manual", f"Plot area set manually: {manual}")
            state.save("manual plot area")
            state.flash(t('استخراج با محدوده جدید انجام شد.'))
            st.rerun()
    with t2:
        st.info(t('برای هر محور دست\u200cکم ۲ تیک (ترجیحاً ≥۳ برای کنترل صحت) با «پیکسل» و «مقدار واقعی» وارد کنید. پیکسل تیک\u200cهای تشخیص\u200cداده\u200cشده از قبل پر شده\u200cاند؛ فقط مقدار عددی آن\u200cها را بنویسید.'))
        oc = p.ticks.get("ocr_status", {})
        if oc and not oc.get("available"):
            st.warning(t('OCR در دسترس نیست — مقادیر را دستی وارد کنید. ') + oc.get("help", ""))
        from core.number_readers import METHODS, available, read_ticks
        av = available()
        rm = p.ticks.get("read_methods") or {}
        st.caption(t('روش استفاده\u200cشده: ') + (", ".join(f"{k.upper()}={v}" for k, v in rm.items()) or t('هیچ\u200cکدام (ورود دستی)')))
        st.markdown(t('**خواندن مجدد اعداد محورها با روش دیگر:**'))
        mcols = st.columns(4)
        for i, m in enumerate(["builtin", "tesseract", "easyocr", "spacing"]):
            if mcols[i].button(f"🔢 {t(METHODS[m]).split('(')[0]}", disabled=not av.get(m), key=f"rd_{m}", use_container_width=True):
                img_ = state.working_image()
                rd = read_ticks(img_, p.plot_area, p.ticks.get("pixels", {}), m, p)
                done = []
                for axis, attr in (("x", "calib_x"), ("y", "calib_y"), ("y2", "calib_y2")):
                    if len(rd.get(axis) or []) >= 2:
                        try:
                            setattr(p, attr, ac.calibrate(axis, rd[axis], source=m)); done.append(axis.upper())
                        except ValueError as e:
                            st.error(f"{axis}: {e}")
                if done:
                    p.recompute_values()
                    try:
                        from analysis.mathematical_analysis import analyze_project
                        analyze_project(p)
                    except Exception:  # noqa: BLE001
                        pass
                    state.save(f"read numbers ({m})"); state.flash(t('محورهای {} با روش {} کالیبره شدند.', ', '.join(done), m))
                    st.rerun()
                else:
                    st.error(t('این روش نتوانست اعداد سازگار بخواند؛ روش دیگری را امتحان کنید یا دستی وارد کنید.'))
        tk = p.ticks.get("pixels", {"x": [], "y": [], "y2": []})
        cx, cy, cy2 = st.columns(3)
        with cx:
            mj = tk.get("major", {})
            dfx, scx = calibration_editor(p, "x", "calib_x", mj.get("x") or tk.get("x", []))
        with cy:
            dfy, scy = calibration_editor(p, "y", "calib_y", mj.get("y") or tk.get("y", []))
        with cy2:
            use_y2 = st.checkbox(t('محور Y دوم (Dual Y)'), bool(p.calib_y2.ready or tk.get("y2")))
            dfy2, scy2 = (calibration_editor(p, "y2", "calib_y2", tk.get("y2", [])) if use_y2 else (None, None))
        if st.button(t('✅ اعمال کالیبراسیون'), type="primary"):
            ok = True
            for axis, df, sc, attr in (("x", dfx, scx, "calib_x"), ("y", dfy, scy, "calib_y"), ("y2", dfy2, scy2, "calib_y2")):
                if df is None:
                    continue
                refs = [[float(r.pixel), float(r.value), "manual"] for r in df.itertuples()
                        if r.use and pd.notna(r.pixel) and pd.notna(r.value)]
                try:
                    cal = ac.calibrate(axis, refs, None if sc == "auto" else sc, source="manual")
                    setattr(p, attr, cal)
                    p.add_log("calibration", f"{axis}: manual, scale={cal.scale}, ticks={len(cal.ref_points)}, rms={cal.error_px:.3f}px")
                except ValueError as e:
                    if axis != "y2":
                        st.error(t('محور {}: {}', axis.upper(), e))
                        ok = False
            if ok:
                p.recompute_values()
                from core.confidence_estimator import quality_assessment
                from core.pipeline import resample_all
                resample_all(p, st.session_state.opt, st.session_state.work)
                p.quality = quality_assessment(p, p.image_meta.get("quality", {}))
                p.status = "digitized"
                try:
                    from analysis.mathematical_analysis import analyze_project
                    analyze_project(p)
                except Exception as e:  # noqa: BLE001
                    st.warning(t('تحلیل خودکار انجام نشد: {}', e))
                state.save("calibration")
                state.flash(t('کالیبراسیون اعمال شد و مقادیر همه نقاط بازمحاسبه شد.'))
                st.rerun()
        if p.calibrated:
            st.success(t('محورها کالیبره هستند. اکنون می\u200cتوانید به «دیجیتالی\u200cسازی» و «تحلیل ریاضی» بروید.'))
    with t3:
        c = p.chart
        st.markdown(t('نوع نمودار تشخیص\u200cداده\u200cشده: **{}** {}', type_label(c.chart_type), ui.conf_badge(c.chart_type_confidence)),
                    unsafe_allow_html=True)
        if c.chart_type_alternatives:
            st.caption(t('گزینه\u200cهای دیگر: ') + t('، ').join(f"{type_label(k)} ({v})" for k, v in c.chart_type_alternatives))
        opts = type_options()
        keys = [k for k, _ in opts]
        ct = st.selectbox(t('انتخاب/اصلاح دستی نوع نمودار'), keys, index=keys.index(c.chart_type) if c.chart_type in keys else len(keys) - 1,
                          format_func=lambda k: dict(opts)[k])
        f1, f2 = st.columns(2)
        title = f1.text_input(t('عنوان نمودار'), c.title or "", placeholder=t('در تصویر موجود نیست → نامشخص'))
        xl = f1.text_input(t('عنوان محور X'), c.x_label or "", placeholder=t('خالی = نامشخص (حدس زده نمی\u200cشود)'))
        xu = f1.text_input(t('واحد X'), c.x_unit or "")
        yl = f2.text_input(t('عنوان محور Y'), c.y_label or "")
        yu = f2.text_input(t('واحد Y'), c.y_unit or "")
        y2l = f2.text_input(t('عنوان محور Y دوم'), c.y2_label or "")
        if st.button(t('💾 ذخیره اطلاعات نمودار')):
            if ct != c.chart_type:
                c.chart_type, c.chart_type_source = ct, "manual"
            c.title, c.x_label, c.x_unit = title or None, xl or None, xu or None
            c.y_label, c.y_unit, c.y2_label = yl or None, yu or None, y2l or None
            p.add_log("manual", f"Chart info edited: type={c.chart_type}, x='{c.x_label}' [{c.x_unit}], y='{c.y_label}' [{c.y_unit}]")
            state.save("chart info")
            state.flash(t('اطلاعات نمودار ذخیره شد.'))
            st.rerun()
    with t4:
        st.caption(t('پیش\u200cپردازش و استخراج کامل را با تنظیمات جدید از تصویر اصلی تکرار کنید (کالیبراسیون دستی حفظ نمی\u200cشود اگر مقیاس تصویر تغییر کند).'))
        opt = settings_form("re")
        crop = st.checkbox(t('برش (Crop) تصویر اصلی'))
        cr = None
        if crop:
            q = st.columns(4)
            cr = (q[0].number_input("x0", 0, orig.shape[1] - 1, 0), q[1].number_input("y0", 0, orig.shape[0] - 1, 0),
                  q[2].number_input("x1", 1, orig.shape[1], orig.shape[1]), q[3].number_input("y1", 1, orig.shape[0], orig.shape[0]))
        if st.button(t('🔄 پردازش مجدد کامل')):
            opt.preprocess.crop = cr
            from models.data_models import AxisCalibration
            p.calib_x, p.calib_y, p.calib_y2 = AxisCalibration(axis="x"), AxisCalibration(axis="y"), AxisCalibration(axis="y2")
            if run_analysis(p, orig, opt) is not None:
                state.flash(t('پردازش مجدد انجام شد؛ کالیبراسیون را دوباره وارد کنید.'), "warning")
                st.rerun()
