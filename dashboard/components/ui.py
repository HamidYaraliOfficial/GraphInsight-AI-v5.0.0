
"""Dashboard design system (v4.2).

Layout is built WITHOUT Streamlit's native sidebar: a custom navigation column
(dark navy, collapsible) + content column. In Persian (RTL) the navigation sits on
the right, in English/Chinese (LTR) on the left — all horizontal blocks follow the
reading direction. Material icon fonts are never overridden (fixes "keyboard_double…"
text showing instead of icons)."""
from __future__ import annotations

import base64

import streamlit as st

from config.settings import ASSETS_DIR, AUTHOR_EN, GITHUB_URL, LINKEDIN_URL
from i18n import LANGUAGES, direction, get_language, t

THEMES = {
    "light": {"bg": "#F4F6FB", "surface": "#FFFFFF", "text": "#1F2937", "heading": "#0F172A", "muted": "#6B7280",
              "border": "#E5E7EB", "accent": "#2E5BDA", "accent_soft": "#EAF0FF", "input": "#FFFFFF", "hover": "#F3F4F6"},
    "dark": {"bg": "#0E1424", "surface": "#18213A", "text": "#E5E9F5", "heading": "#FFFFFF", "muted": "#9AA6BF",
             "border": "#2B3754", "accent": "#6C8CFF", "accent_soft": "rgba(108,140,255,.16)", "input": "#111a2e", "hover": "#222c47"},
}
NAV = "linear-gradient(180deg,#0E1A3D 0%,#14245A 55%,#1A2E6E 100%)"


def logo_b64() -> str:
    try:
        return base64.b64encode((ASSETS_DIR / "logo" / "logo.svg").read_bytes()).decode()
    except OSError:
        return ""


def inject_css(theme: str = "light"):
    c = THEMES["dark" if theme == "dark" else "light"]
    lang = get_language()
    rtl = direction(lang) == "rtl"
    d = "rtl" if rtl else "ltr"
    al = "right" if rtl else "left"
    font = {"fa": "Vazirmatn", "en": "Inter", "zh": "'Noto Sans SC'"}[lang]
    st.markdown(f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/Vazirmatn-font-face.css');
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Sans+SC:wght@400;500;700&display=swap');

/* fonts: text only — icon fonts untouched */
html, body, p, label, li, h1, h2, h3, h4, h5, input, textarea, button,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"], .gi * {{ font-family: {font}, Vazirmatn, Inter, 'Noto Sans SC', Tahoma, sans-serif; }}
[data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons, span[class*="material"] {{
  font-family: 'Material Symbols Rounded', 'Material Icons' !important; }}

/* hide native chrome */
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer,
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}
.stApp {{ background: {c['bg']}; color: {c['text']}; }}
[data-testid="stMainBlockContainer"], .main .block-container {{ max-width: 100% !important; padding: .9rem 1.1rem 1.5rem 1.1rem !important; }}

/* reading direction: columns follow language, content inside columns is RTL/LTR */

[data-testid="stColumn"], [data-testid="stVerticalBlock"], [data-testid="stMarkdownContainer"],
[data-testid="stWidgetLabel"], .stTabs, [data-testid="stExpander"] {{ direction: {d}; text-align: {al}; }}
[data-testid="stDataFrame"], .js-plotly-plot, .katex, code, pre {{ direction: ltr; text-align: left; }}

/* text colours */
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ color: {c['heading']} !important; }}
.stApp p, .stApp li, .stApp label, [data-testid="stMarkdownContainer"] {{ color: {c['text']}; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .stApp small {{ color: {c['muted']} !important; }}

/* inputs */
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"] > div,
.stApp [data-testid="stNumberInputContainer"] {{ background: {c['input']} !important; color: {c['text']} !important;
  border-color: {c['border']} !important; border-radius: 10px !important; }}
.stApp [data-baseweb="select"] div, .stApp input {{ color: {c['text']} !important; }}
div[data-baseweb="popover"] ul, div[data-baseweb="popover"] li {{ background: {c['surface']} !important; color: {c['text']} !important; }}
.stApp [data-testid="stFileUploaderDropzone"] {{ background: {c['surface']}; border: 1.5px dashed {c['accent']}66; border-radius: 14px; }}
.stApp [data-testid="stFileUploaderDropzone"] * {{ color: {c['text']}; }}
.stApp [data-testid="stExpander"] {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
.stApp [data-testid="stExpander"] summary p {{ color: {c['text']} !important; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: {c['border']} !important; border-radius: 16px !important; }}
.stTabs [data-baseweb="tab"] p {{ color: {c['muted']} !important; }}
.stTabs [aria-selected="true"] p {{ color: {c['accent']} !important; font-weight: 700; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {c['accent']} !important; }}

/* buttons (content area) */
.stButton button, .stDownloadButton button {{ border-radius: 10px; font-weight: 600; border: 1px solid {c['border']};
  background: {c['surface']}; color: {c['text']}; }}
.stButton button:hover, .stDownloadButton button:hover {{ border-color: {c['accent']}; color: {c['accent']}; }}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {{ background: {c['accent']}; border-color: {c['accent']}; }}
.stButton button[kind="primary"] p {{ color: #fff !important; }}

/* ===== navigation panel ===== */
[data-testid="stColumn"]:has(.st-key-gi_nav) {{ background: {NAV}; border-radius: 0; align-self: stretch;
  min-height: calc(100vh - 1.8rem); padding: 18px 12px !important; position: sticky; top: .9rem; border-radius: 18px; }}
.st-key-gi_nav, .st-key-gi_nav * {{ color: #E6ECFF !important; }}
.st-key-gi_nav [data-testid="stMarkdownContainer"] p {{ color: #E6ECFF !important; }}
.st-key-gi_nav .stButton button {{ background: transparent !important; border: none !important; box-shadow: none !important;
  padding: 9px 12px; min-height: 40px; border-radius: 12px; width: 100%; }}
.st-key-gi_nav .stButton button > div {{ justify-content: {'flex-end' if rtl else 'flex-start'} !important; width: 100%; }}
.st-key-gi_nav .stButton button p {{ font-size: .95rem; font-weight: 500; color: #DCE4FF !important; }}
.st-key-gi_nav .stButton button:hover {{ background: rgba(255,255,255,.08) !important; }}
.st-key-gi_nav .stButton button[kind="primary"] {{ background: rgba(120,145,255,.30) !important;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,.12) !important; }}
.st-key-gi_nav .stButton button[kind="primary"] p {{ color: #FFFFFF !important; font-weight: 700; }}
.st-key-gi_nav [data-baseweb="select"] > div {{ background: rgba(255,255,255,.08) !important; border-color: rgba(255,255,255,.18) !important; }}
.st-key-gi_nav [data-baseweb="select"] div {{ color: #fff !important; }}
.st-key-gi_nav hr {{ border-color: rgba(255,255,255,.14); }}
.st-key-gi_collapse .stButton button {{ justify-content: center; }}
.st-key-gi_collapse .stButton button > div {{ justify-content: center !important; }}
.gi-brand {{ display:flex; align-items:center; gap:10px; margin: 0 4px 12px 4px; direction: {d}; }}
.gi-brand img {{ width: 40px; height: 40px; border-radius: 10px; }}
.gi-brand b {{ font-size: 1.2rem; font-weight: 800; color: #fff !important; }}
.gi-brand small {{ display:block; font-size: .75rem; color: #A9B7E8 !important; }}
.gi-nav-sec {{ font-size:.72rem; letter-spacing:.06em; color:#93A3D8 !important; margin: 14px 10px 4px 10px; font-weight:700; }}
.gi-proj {{ background: rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); border-radius:12px; padding:10px 12px; font-size:.82rem; }}
.gi-links {{ display:flex; gap:8px; margin-top:10px; }}
.gi-links a {{ flex:1; display:inline-flex; justify-content:center; align-items:center; gap:6px; padding:7px 8px; border-radius:10px;
  background: rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.15); text-decoration:none; font-size:.8rem; }}
.gi-links a:hover {{ background: rgba(255,255,255,.16); }}

/* ===== content components ===== */
.gi-steps {{ display:flex; gap:10px; margin: 0 0 14px 0; direction: {d}; flex-wrap: wrap; }}
.gi-step {{ flex:1; min-width:120px; display:flex; align-items:center; gap:10px; padding:9px 14px; border-radius:12px;
  background:{c['surface']}; border:1.5px solid {c['border']}; font-size:.88rem; color:{c['muted']}; }}
.gi-step span {{ min-width:34px; height:24px; border-radius:999px; display:inline-flex; align-items:center; justify-content:center;
  background:{c['hover']}; color:{c['muted']}; font-weight:700; font-size:.78rem; }}
.gi-step.done {{ border-color:#22C55E; color:{c['text']}; }}
.gi-step.done span {{ background:#16A34A; color:#fff; }}
.gi-hero {{ border-radius: 14px; padding: 18px 26px; margin-bottom: 14px; direction: {d}; text-align: {al};
  background: linear-gradient({'270deg' if rtl else '90deg'}, #0E1A3D 0%, #2E5BDA 55%, #7C5CFA 100%); }}
.gi-hero h1 {{ color:#fff !important; margin:0; font-size:1.9rem; font-weight:800; }}
.gi-hero p {{ color:#E1E8FF !important; margin:6px 0 0 0; font-size:.98rem; }}
.gi-card {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:16px; padding:16px 18px; margin-bottom:12px;
  box-shadow: 0 1px 3px rgba(15,23,42,.05); color:{c['text']}; direction:{d}; text-align:{al}; }}
.gi-card * {{ color:{c['text']}; }}
.gi-kpi-label {{ color:{c['muted']} !important; font-size:.86rem; }}
.gi-kpi {{ color:{c['accent']} !important; font-size:1.95rem; font-weight:800; margin-top:6px; line-height:1.1; }}
.gi-badge {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:.76rem; font-weight:600; background:{c['hover']}; }}
.gi-ok {{ background:rgba(34,197,94,.16) !important; color:#15803D !important; }}
.gi-warn {{ background:rgba(245,158,11,.18) !important; color:#B45309 !important; }}
.gi-bad {{ background:rgba(239,68,68,.15) !important; color:#B91C1C !important; }}
.gi-footer {{ margin-top: 26px; padding-top: 12px; border-top: 1px solid {c['border']}; color: {c['muted']}; font-size: .8rem; text-align:center; }}
.gi-footer a {{ color: {c['accent']} !important; text-decoration: none; margin: 0 6px; }}

/* ===== v4.3 fixes: RTL alignment everywhere ===== */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ direction: {d}; }}
[data-testid="stHorizontalBlock"] {{ direction: {d} !important; flex-direction: row !important; }}
.stButton button, .stDownloadButton button {{ direction: {d}; }}
.stButton button [data-testid="stMarkdownContainer"], .stButton button p {{ text-align: {al} !important; width: 100%; }}
.st-key-gi_nav, .st-key-gi_nav * {{ direction: {d}; }}
.st-key-gi_nav .stButton button {{ justify-content: {'flex-end' if rtl else 'flex-start'} !important; text-align: {al} !important; }}
.st-key-gi_nav .stButton button > div, .st-key-gi_nav .stButton button [data-testid="stMarkdownContainer"] {{
  display: flex !important; justify-content: {'flex-start' if rtl else 'flex-start'} !important; width: 100% !important; }}
.st-key-gi_nav .stButton button p {{ text-align: {al} !important; width: 100%; }}
.st-key-gi_collapse .stButton button p {{ text-align: center !important; }}
.gi-nav-sec {{ text-align: {al}; }}
/* toggle / checkbox / radio rows follow direction */
[data-testid="stCheckbox"] label, [data-baseweb="checkbox"], .stToggle label, [data-testid="stWidgetLabel"] {{
  direction: {d}; justify-content: {'flex-start'}; text-align: {al}; }}
.st-key-gi_nav [data-baseweb="checkbox"] {{ flex-direction: row; gap: 10px; }}
.st-key-gi_nav [data-baseweb="checkbox"] > div:last-child, .st-key-gi_nav [data-baseweb="checkbox"] p {{ color:#E6ECFF !important; }}
[data-baseweb="select"] {{ direction: {d}; }}
[data-baseweb="select"] div {{ text-align: {al}; }}

/* ===== v4.3 fixes: alerts / info boxes readable in both themes ===== */
[data-testid="stAlert"], [data-testid="stAlertContainer"], div[role="alert"] {{ direction: {d}; text-align: {al}; border-radius: 12px; }}
[data-testid="stAlertContainer"] {{ background: {c['surface']} !important; border: 1px solid {c['border']} !important;
  border-{'right' if rtl else 'left'}: 4px solid {c['accent']} !important; }}
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] div, [data-testid="stAlertContainer"] span,
[data-testid="stAlertContainer"] li {{ color: {c['text']} !important; }}
[data-testid="stAlertContentWarning"], [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ border-{'right' if rtl else 'left'}-color: #F59E0B !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ border-{'right' if rtl else 'left'}-color: #EF4444 !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ border-{'right' if rtl else 'left'}-color: #22C55E !important; }}
/* dataframe / table header in dark */
[data-testid="stDataFrame"] {{ background: {c['surface']}; }}
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricLabel"] * {{ color: {c['text']} !important; }}
/* progress bar text */
[data-testid="stProgress"] p {{ color: {c['text']} !important; }}
.st-key-gi_nav [data-testid="stProgress"] p {{ color: #E6ECFF !important; }}
</style>""", unsafe_allow_html=True)


GH_SVG = ('<svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 '
          '7.59.4.07.55-.17.55-.38v-1.49c-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 '
          '1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08'
          '-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 014 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 '
          '3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')
LI_SVG = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04'
          '-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28z'
          'M5.34 7.43a2.06 2.06 0 110-4.13 2.06 2.06 0 010 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54'
          'C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/></svg>')


def brand(version: str, compact: bool = False):
    if compact:
        st.markdown(f'<div class="gi-brand" style="justify-content:center"><img src="data:image/svg+xml;base64,{logo_b64()}"/></div>',
                    unsafe_allow_html=True)
        return
    st.markdown(f'<div class="gi-brand"><img src="data:image/svg+xml;base64,{logo_b64()}"/>'
                f'<div><b>GraphInsight AI</b><small>v{version} — {AUTHOR_EN}</small></div></div>', unsafe_allow_html=True)


def nav_section(text: str):
    st.markdown(f'<div class="gi-nav-sec">{text}</div>', unsafe_allow_html=True)


def menu_title(text: str):  # backward compatibility
    nav_section(text)


def author_links():
    st.markdown(f'<div class="gi-links"><a href="{GITHUB_URL}" target="_blank">{GH_SVG} GitHub</a>'
                f'<a href="{LINKEDIN_URL}" target="_blank">{LI_SVG} LinkedIn</a></div>', unsafe_allow_html=True)


def footer(version: str):
    st.markdown(f'<div class="gi-footer">GraphInsight AI v{version} — © 2026 Hamid Yarali (حمید یارعلی)'
                f'<br><a href="{GITHUB_URL}" target="_blank">GitHub</a>·<a href="{LINKEDIN_URL}" target="_blank">LinkedIn</a></div>',
                unsafe_allow_html=True)


def hero(title: str, subtitle: str, chips: list | None = None):
    st.markdown(f'<div class="gi-hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def kpi(col, label: str, value, icon: str = ""):
    col.markdown(f'<div class="gi-card"><div class="gi-kpi-label">{label}</div><div class="gi-kpi">{value}</div></div>',
                 unsafe_allow_html=True)


def badge(text: str, level: str = "") -> str:
    cls = {"ok": "gi-ok", "warn": "gi-warn", "bad": "gi-bad"}.get(level, "")
    return f'<span class="gi-badge {cls}">{text}</span>'


def conf_badge(v: float) -> str:
    v = v or 0.0
    return badge(f"{v * 100:.0f}%", "ok" if v >= 0.75 else "warn" if v >= 0.5 else "bad")


def card(html: str):
    st.markdown(f'<div class="gi-card">{html}</div>', unsafe_allow_html=True)


def workflow(project):
    steps = [(t("بارگذاری"), project is not None), (t("تشخیص منحنیها"), bool(project and project.series)),
             (t("کالیبراسیون"), bool(project and project.calibrated)),
             (t("استخراج نقاط"), bool(project and project.calibrated and project.total_points() > 0)),
             (t("تحلیل"), bool(project and project.analysis.get("math"))),
             (t("گزارش"), bool(project and any(l["step"] == "export" for l in project.log)))]
    html = '<div class="gi-steps">'
    for i, (name, done) in enumerate(steps, 1):
        html += f'<div class="gi-step {"done" if done else ""}"><span>{"✓" if done else i}</span>{name}</div>'
    st.markdown(html + "</div>", unsafe_allow_html=True)


def plotly_template(theme: str) -> str:
    return "plotly_dark" if theme == "dark" else "plotly_white"
