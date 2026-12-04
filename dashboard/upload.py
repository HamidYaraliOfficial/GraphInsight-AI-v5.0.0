"""Page 2 — New Analysis: upload (multi-file, PDF page select), preview, settings, run."""
from __future__ import annotations

from i18n import t  # noqa: E402

import streamlit as st

from config.settings import MAX_UPLOAD_MB, SAMPLE_DIR
from core.image_loader import LoadError, image_meta, load_bytes
from core.image_preprocessor import PreprocessOptions
from core.pipeline import Cancelled, ExtractionOptions, analyze_image
from dashboard.components import state


def settings_form(prefix="new") -> ExtractionOptions:
    o: ExtractionOptions = st.session_state.opt
    with st.expander(t('⚙️ تنظیمات استخراج و پیش\u200cپردازش'), expanded=False):
        c1, c2, c3 = st.columns(3)
        mode = c1.selectbox(t('روش نمونه\u200cبرداری'), ["adaptive", "uniform", "all", "markers"],
                            index=["adaptive", "uniform", "all", "markers"].index(o.mode), key=f"{prefix}_mode",
                            format_func=lambda m: {"adaptive": t('تطبیقی (بر اساس انحنا)'), "uniform": t('یکنواخت (تعداد نقاط)'),
                                                   "all": t('همه ستون\u200cها (حداکثر تراکم)'), "markers": t('فقط Markerهای اصلی')}[m])
        n_points = c2.number_input(t('تعداد نقاط (حالت یکنواخت)'), 10, 20000, o.n_points, key=f"{prefix}_np")
        tol = c3.number_input(t('تلرانس تطبیقی (px)'), 0.1, 10.0, float(o.tol_px), 0.05, key=f"{prefix}_tol")
        c4, c5, c6 = st.columns(3)
        maxsp = c4.number_input(t('حداکثر فاصله نقاط (px)'), 2.0, 200.0, float(o.max_spacing_px), key=f"{prefix}_ms")
        merge = c5.slider(t('حساسیت تفکیک رنگ (ΔE)'), 8.0, 45.0, float(o.merge_de), key=f"{prefix}_de",
                          help=t('کمتر = تفکیک منحنی\u200cهای با رنگ نزدیک؛ بیشتر = ادغام سایه\u200cهای یک رنگ'))
        minpx = c6.number_input(t('حداقل پیکسل هر سری'), 10, 5000, o.min_pixels, key=f"{prefix}_mp")
        c7, c8, c9 = st.columns(3)
        dark = c7.checkbox(t('استخراج منحنی\u200cهای سیاه/خاکستری'), o.include_dark_curves, key=f"{prefix}_dk")
        grid = c8.checkbox(t('حذف خطوط شبکه'), o.remove_grid, key=f"{prefix}_gr")
        mk = c9.checkbox(t('تشخیص Marker و Error bar'), o.detect_markers, key=f"{prefix}_mk")
        st.markdown(t('**پیش\u200cپردازش**'))
        d1, d2, d3, d4 = st.columns(4)
        den = d1.selectbox(t('حذف نویز'), ["none", "median", "bilateral", "nlmeans"], key=f"{prefix}_dn",
                           index=["none", "median", "bilateral", "nlmeans"].index(o.preprocess.denoise))
        con = d2.slider(t('کنتراست'), 0.5, 2.5, float(o.preprocess.contrast), 0.05, key=f"{prefix}_ct")
        bri = d3.slider(t('روشنایی'), 0.5, 1.8, float(o.preprocess.brightness), 0.05, key=f"{prefix}_br")
        up = d4.selectbox(t('بزرگ\u200cنمایی'), [0.0, 1.0, 1.5, 2.0, 3.0], key=f"{prefix}_up",
                          format_func=lambda v: t('خودکار') if v == 0 else f"×{v}",
                          index=0 if o.preprocess.auto_upscale_min_side else 1)
        e1, e2, e3 = st.columns(3)
        desk = e1.checkbox(t('اصلاح کجی خودکار'), o.preprocess.deskew, key=f"{prefix}_dsk")
        rot = e2.number_input(t('چرخش دستی (درجه)'), -180.0, 180.0, float(o.preprocess.rotate_deg), 0.5, key=f"{prefix}_rot")
        bg = e3.checkbox(t('حذف پس\u200cزمینه'), o.preprocess.remove_background, key=f"{prefix}_bg")
        sharpen = st.checkbox(t('افزایش وضوح (Unsharp mask)'), o.preprocess.sharpen, key=f"{prefix}_sh")
        st.markdown(t('**روش خواندن اعداد روی محورها**'))
        from core.number_readers import METHODS, available
        av = available()
        keys = list(METHODS)
        ocrm = st.selectbox(t('روش'), keys, index=keys.index(o.ocr_method) if o.ocr_method in keys else 0, key=f"{prefix}_ocr",
                            format_func=lambda k: t(METHODS[k]) + ("" if av.get(k, True) else t('  — نصب نیست')))
    pre = PreprocessOptions(upscale=1.0 if up == 0 else up, auto_upscale_min_side=700 if up == 0 else 0, denoise=den,
                            contrast=con, brightness=bri, sharpen=sharpen, deskew=desk, rotate_deg=rot, remove_background=bg)
    o = ExtractionOptions(mode=mode, n_points=int(n_points), tol_px=float(tol), max_spacing_px=float(maxsp), merge_de=float(merge),
                          min_pixels=int(minpx), include_dark_curves=dark, remove_grid=grid, detect_markers=mk,
                          detect_error_bars=mk, preprocess=pre, ocr_method=ocrm)
    st.session_state.opt = o
    return o


def run_analysis(p, original, opt, vector_paths=None, panel_index=None, manual_area=None):
    bar = st.progress(0.0, text=t('شروع پردازش…'))
    cancel_key = f"cancel_{p.id}"

    def cb(frac, msg):
        bar.progress(min(1.0, frac), text=msg)
        return not st.session_state.get(cancel_key, False)
    try:
        work = analyze_image(original, p, opt, progress=cb, vector_paths=vector_paths, panel_index=panel_index,
                             manual_area=manual_area)
    except Cancelled:
        st.warning(t('عملیات لغو شد.'))
        return None
    except Exception as e:  # noqa: BLE001
        p.add_log("error", f"Pipeline failure: {e}", "error")
        st.error(t('خطا در پردازش: {}\n\nراه\u200cحل پیشنهادی: محدوده نمودار را دستی تعیین کنید یا تنظیمات پیش\u200cپردازش را تغییر دهید.', e))
        return None
    st.session_state.images["original"] = original
    st.session_state.images["processed"] = work["processed"]
    st.session_state.work = work
    state.manager().save_image(p.id, "processed", work["processed"])
    state.save("auto-analysis")
    bar.progress(1.0, text=t('پایان'))
    return work


def render():
    st.header(t('🆕 تحلیل جدید'))
    st.caption(t('فرمت\u200cهای مجاز: PNG, JPG, JPEG, TIFF, BMP, WEBP, SVG, PDF — حداکثر {} MB برای هر فایل', MAX_UPLOAD_MB))
    files = st.file_uploader(t('تصویر(ها) یا PDF را اینجا رها کنید (Drag & Drop)'), accept_multiple_files=True,
                             type=["png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp", "svg", "pdf"])
    samples = sorted([p for p in SAMPLE_DIR.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")]) if SAMPLE_DIR.exists() else []
    use_sample = None
    if samples:
        with st.expander(t('🧪 نمودارهای نمونه (Sample Data)')):
            use_sample = st.selectbox(t('انتخاب نمونه'), ["—"] + [s.name for s in samples])
    items = []
    errors = []
    for f in files or []:
        data = f.getvalue()
        try:
            if f.name.lower().endswith(".pdf"):
                from core.pdf_processor import pdf_page_count
                n = pdf_page_count(data)
                pages = st.multiselect(t('صفحات «{}»', f.name), list(range(1, n + 1)), default=[1], key=f"pg_{f.name}")
                for pg in pages:
                    items += [(li, len(data)) for li in load_bytes(data, f.name, pdf_page=pg - 1)]
            else:
                items += [(li, len(data)) for li in load_bytes(data, f.name)]
        except LoadError as e:
            errors.append(str(e))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{f.name}: {e}")
    if use_sample and use_sample != "—":
        sp = SAMPLE_DIR / use_sample
        items += [(li, sp.stat().st_size) for li in load_bytes(sp.read_bytes(), sp.name)]
    for e in errors:
        st.error(e)
    if not items:
        return
    st.subheader(t('پیش\u200cنمایش ({} تصویر)', len(items)))
    cols = st.columns(min(4, len(items)))
    for i, (li, _) in enumerate(items):
        with cols[i % len(cols)]:
            st.image(li.rgb, caption=f"{li.name} — {li.size[0]}×{li.size[1]}", use_container_width=True)
            if li.vector_paths:
                st.caption(t('✅ {} مسیر برداری یافت شد (استخراج دقیق)', len(li.vector_paths)))
    opt = settings_form()
    c1, c2 = st.columns([1, 1])
    use_vec = c1.checkbox(t('استفاده از مسیرهای برداری PDF/SVG در صورت وجود'), True)
    if c2.button(t('⏹ لغو عملیات')):
        if state.project():
            st.session_state[f"cancel_{state.project().id}"] = True
    if st.button(t('🚀 شروع تحلیل خودکار'), type="primary", use_container_width=True):
        last = None
        for li, nbytes in items:
            meta = image_meta(li, nbytes)
            p = state.manager().create(li.name.rsplit(".", 1)[0], li.rgb, meta)
            state.set_project(p, {"original": li.rgb})
            st.session_state[f"cancel_{p.id}"] = False
            st.write(f"**{li.name}**")
            w = run_analysis(p, li.rgb, opt, li.vector_paths if use_vec else None)
            if w is not None:
                last = p
                if not p.calibrated:
                    st.warning(t('«{}»: {} سری شناسایی شد. کالیبراسیون خودکار ممکن نشد — مقادیر تیک\u200cها را در صفحه «پردازش تصویر» وارد کنید.', li.name, len(p.series)))
                else:
                    try:
                        from analysis.mathematical_analysis import analyze_project
                        analyze_project(p)
                        state.save("auto analysis")
                    except Exception as e:  # noqa: BLE001
                        st.warning(t('تحلیل خودکار انجام نشد: {}', e))
                    st.success(t('«{}»: {} منحنی، {} نقطه با X و Y واقعی (کالیبراسیون خودکار: X={}, Y={}).', li.name, len(p.series), p.total_points(), [r[1] for r in p.calib_x.ref_points], [r[1] for r in p.calib_y.ref_points]))
                if p.chart.chart_type_confidence < 0.6:
                    st.info(t('نوع نمودار با اطمینان کافی تشخیص داده نشد؛ در صفحه «پردازش تصویر» آن را دستی انتخاب کنید.'))
        if last:
            state.flash(t('تحلیل انجام شد. اکنون کالیبراسیون و منحنی\u200cها را بازبینی کنید.'))
            st.session_state.page = "processing"
            st.rerun()
