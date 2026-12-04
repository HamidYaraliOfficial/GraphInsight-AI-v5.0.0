
"""Internationalisation: Persian (fa, RTL), English (en, LTR), Chinese (zh, LTR).

Source strings in the UI are Persian; `t()` returns the translation for the active
language. Placeholders are positional `{}` and are substituted sequentially (no
str.format, so literal braces in text are safe). Add a language by dropping a
`<code>.json` file in this folder and an entry in LANGUAGES."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).resolve().parent
LANGUAGES = {
    "fa": {"name": "فارسی", "dir": "rtl", "flag": "🇮🇷", "font": "Vazirmatn"},
    "en": {"name": "English", "dir": "ltr", "flag": "🇬🇧", "font": "Inter"},
    "zh": {"name": "中文", "dir": "ltr", "flag": "🇨🇳", "font": "Noto Sans SC"},
}
_CURRENT = {"lang": "fa"}


_INVISIBLE = dict.fromkeys(map(ord, "\u200c\u200d\u200e\u200f\ufeff\ufe0f"), None)


def _norm(s: str) -> str:
    """Normalise keys: drop zero-width joiners/marks and emoji variation selectors."""
    return s.translate(_INVISIBLE).strip()


@lru_cache(maxsize=8)
def _catalog(lang: str) -> dict:
    p = _DIR / f"{lang}.json"
    raw = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {_norm(k): v for k, v in raw.items()}


def set_language(lang: str) -> None:
    _CURRENT["lang"] = lang if lang in LANGUAGES else "fa"


def get_language() -> str:
    try:
        import streamlit as st
        return st.session_state.get("lang", _CURRENT["lang"])
    except Exception:  # noqa: BLE001
        return _CURRENT["lang"]


def direction(lang: str | None = None) -> str:
    return LANGUAGES[lang or get_language()]["dir"]


def t(key: str, *args) -> str:
    lang = get_language()
    s = key if lang == "fa" else _catalog(lang).get(_norm(key), key)
    for a in args:
        if "{}" not in s:
            break
        s = s.replace("{}", str(a), 1)
    return s


def coverage(lang: str) -> float:
    """Share of source strings translated (used by tests)."""
    en = _catalog("en")
    return len(_catalog(lang)) / max(1, len(en))
