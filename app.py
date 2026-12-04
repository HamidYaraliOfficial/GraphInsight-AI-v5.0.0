
"""GraphInsight AI v4.2 — Streamlit entry point.
Run:  streamlit run app.py --server.address 127.0.0.1 --server.port 8501
Author: Hamid Yarali — https://github.com/HamidYaraliOfficial — https://www.linkedin.com/in/hamidyaraliofficial/"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.io as pio  # noqa: E402
import streamlit as st  # noqa: E402

from config.logging_config import get_logger  # noqa: E402
from config.settings import ASSETS_DIR, VERSION  # noqa: E402

st.set_page_config(page_title="GraphInsight AI", page_icon=str(ASSETS_DIR / "logo" / "favicon.png"), layout="wide",
                   initial_sidebar_state="collapsed")

from dashboard import (batch_import, batch_reports, data_explorer, digitization, history, home,  # noqa: E402
                       image_processing, mathematical_analysis, reports, series_analysis, smart_extraction,
                       statistical_analysis, upload, visualization)
from dashboard.components import state, ui  # noqa: E402
from i18n import LANGUAGES, set_language, t  # noqa: E402

log = get_logger("app")

PAGES = {
    "overview": ("🏠 نمای کلی", home.render),
    "new": ("🆕 تحلیل جدید", upload.render),
    "batch_import": ("🧩 ورود چندگانه", batch_import.render),
    "processing": ("🖼️ پردازش تصویر", image_processing.render),
    "digitization": ("〰️ دیجیتالیسازی", digitization.render),
    "explorer": ("🗂️ کاوش دادهها", data_explorer.render),
    "series": ("🔬 تحلیل هر منحنی", series_analysis.render),
    "math": ("∑ تحلیل ریاضی", mathematical_analysis.render),
    "stats": ("📊 تحلیل آماری", statistical_analysis.render),
    "viz": ("🎨 مصورسازی", visualization.render),
    "reports": ("📑 گزارشها", reports.render),
    "batch_reports": ("📦 گزارش ترکیبی", batch_reports.render),
    "smart": ("🔎 استخراج هوشمند", smart_extraction.render),
    "history": ("🕘 تاریخچه پروژهها", history.render),
}
SEC = {"menu": {"fa": "منو", "en": "MENU", "zh": "菜单"}, "set": {"fa": "تنظیمات", "en": "SETTINGS", "zh": "设置"},
       "proj": {"fa": "پروژه فعال", "en": "ACTIVE PROJECT", "zh": "当前项目"}}


def _go(page):
    st.session_state.page = page


def _toggle_nav():
    st.session_state.nav_collapsed = not st.session_state.get("nav_collapsed", False)


def navigation(lang: str):
    collapsed = st.session_state.get("nav_collapsed", False)
    with st.container(key="gi_nav"):
        with st.container(key="gi_collapse"):
            st.button("☰" if collapsed else ("❯" if lang == "fa" else "❮"), key="nav_toggle", on_click=_toggle_nav,
                      use_container_width=True, help={"fa": "باز/بستن منو", "en": "Collapse / expand menu", "zh": "折叠/展开菜单"}[lang])
        ui.brand(VERSION, compact=collapsed)
        if not collapsed:
            ui.nav_section(SEC["menu"][lang])
        cur = st.session_state.page if st.session_state.page in PAGES else "overview"
        for k, (label, _) in PAGES.items():
            txt = t(label)
            icon = txt.split(" ", 1)[0]
            st.button(icon if collapsed else txt, key=f"nav_{k}", on_click=_go, args=(k,), use_container_width=True,
                      type="primary" if k == cur else "secondary", help=txt if collapsed else None)
        if collapsed:
            return
        ui.nav_section(SEC["set"][lang])
        langs = list(LANGUAGES)
        new_lang = st.selectbox("lang", langs, index=langs.index(lang), label_visibility="collapsed",
                                format_func=lambda k: f"{LANGUAGES[k]['flag']}  {LANGUAGES[k]['name']}")
        if new_lang != lang:
            st.session_state.lang = new_lang
            st.rerun()
        dark = st.toggle(t("🌙 حالت تیره"), st.session_state.theme == "dark")
        if ("dark" if dark else "light") != st.session_state.theme:
            st.session_state.theme = "dark" if dark else "light"
            st.rerun()
        p = state.project()
        if p:
            ui.nav_section(SEC["proj"][lang])
            q = p.quality.get("overall", 0) if p.quality else 0
            st.markdown(f'<div class="gi-proj"><b>{p.name}</b><br>'
                        + t("سریها: {} | نقاط: {} | {}", len(p.series), p.total_points(),
                            t("✅ کالیبره") if p.calibrated else t("⚠️ کالیبره نشده"))
                        + f"<br>{t('کیفیت استخراج: {}%', f'{q * 100:.0f}')}</div>", unsafe_allow_html=True)
        ui.author_links()


def main():
    state.init()
    st.session_state.setdefault("lang", "fa")
    st.session_state.setdefault("nav_collapsed", False)
    lang = st.session_state.lang
    set_language(lang)
    ui.inject_css(st.session_state.theme)
    base = copy.deepcopy(pio.templates[ui.plotly_template(st.session_state.theme)])
    base.layout.paper_bgcolor = "rgba(0,0,0,0)"
    base.layout.plot_bgcolor = "rgba(0,0,0,0)"
    pio.templates["gi"] = base
    pio.templates.default = "gi"
    ratio = [0.32, 5.0] if st.session_state.nav_collapsed else [1.05, 4.6]
    nav_col, main_col = st.columns(ratio, gap="medium")
    with nav_col:
        navigation(lang)
    with main_col:
        ui.workflow(state.project())
        state.show_flash()
        try:
            PAGES[st.session_state.page if st.session_state.page in PAGES else "overview"][1]()
        except Exception as e:  # noqa: BLE001
            log.exception("Page error")
            st.error(t("خطای غیرمنتظره: {}", e))
            st.caption(t("جزئیات فنی در فایل logs/graphinsight.log ثبت شد."))
        ui.footer(VERSION)


main()
