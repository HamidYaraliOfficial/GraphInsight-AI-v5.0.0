"""Dependency-free Persian/Arabic text shaping + simple bidi for renderers without
complex-script support (ReportLab, Matplotlib). Uses arabic_reshaper/python-bidi when
installed, otherwise a built-in contextual shaper (Unicode presentation forms B)."""
from __future__ import annotations

import re

# letter: (isolated, final, initial, medial); initial/medial None => does not join to next letter
_F = {
    "ا": ("ﺍ", "ﺎ", None, None), "آ": ("ﺁ", "ﺂ", None, None), "أ": ("ﺃ", "ﺄ", None, None), "إ": ("ﺇ", "ﺈ", None, None),
    "ب": ("ﺏ", "ﺐ", "ﺑ", "ﺒ"), "پ": ("ﭖ", "ﭗ", "ﭘ", "ﭙ"), "ت": ("ﺕ", "ﺖ", "ﺗ", "ﺘ"), "ث": ("ﺙ", "ﺚ", "ﺛ", "ﺜ"),
    "ج": ("ﺝ", "ﺞ", "ﺟ", "ﺠ"), "چ": ("ﭺ", "ﭻ", "ﭼ", "ﭽ"), "ح": ("ﺡ", "ﺢ", "ﺣ", "ﺤ"), "خ": ("ﺥ", "ﺦ", "ﺧ", "ﺨ"),
    "د": ("ﺩ", "ﺪ", None, None), "ذ": ("ﺫ", "ﺬ", None, None), "ر": ("ﺭ", "ﺮ", None, None), "ز": ("ﺯ", "ﺰ", None, None),
    "ژ": ("ﮊ", "ﮋ", None, None), "س": ("ﺱ", "ﺲ", "ﺳ", "ﺴ"), "ش": ("ﺵ", "ﺶ", "ﺷ", "ﺸ"), "ص": ("ﺹ", "ﺺ", "ﺻ", "ﺼ"),
    "ض": ("ﺽ", "ﺾ", "ﺿ", "ﻀ"), "ط": ("ﻁ", "ﻂ", "ﻃ", "ﻄ"), "ظ": ("ﻅ", "ﻆ", "ﻇ", "ﻈ"), "ع": ("ﻉ", "ﻊ", "ﻋ", "ﻌ"),
    "غ": ("ﻍ", "ﻎ", "ﻏ", "ﻐ"), "ف": ("ﻑ", "ﻒ", "ﻓ", "ﻔ"), "ق": ("ﻕ", "ﻖ", "ﻗ", "ﻘ"), "ک": ("ﮎ", "ﮏ", "ﮐ", "ﮑ"),
    "ك": ("ﻙ", "ﻚ", "ﻛ", "ﻜ"), "گ": ("ﮒ", "ﮓ", "ﮔ", "ﮕ"), "ل": ("ﻝ", "ﻞ", "ﻟ", "ﻠ"), "م": ("ﻡ", "ﻢ", "ﻣ", "ﻤ"),
    "ن": ("ﻥ", "ﻦ", "ﻧ", "ﻨ"), "و": ("ﻭ", "ﻮ", None, None), "ؤ": ("ﺅ", "ﺆ", None, None), "ه": ("ﻩ", "ﻪ", "ﻫ", "ﻬ"),
    "ة": ("ﺓ", "ﺔ", None, None), "ی": ("ﯼ", "ﯽ", "ﯾ", "ﯿ"), "ي": ("ﻱ", "ﻲ", "ﻳ", "ﻴ"), "ى": ("ﻯ", "ﻰ", None, None),
    "ئ": ("ﺉ", "ﺊ", "ﺋ", "ﺌ"), "ء": ("ﺀ", None, None, None),
}
_LAM_ALEF = {"ا": ("ﻻ", "ﻼ"), "آ": ("ﻵ", "ﻶ"), "أ": ("ﻷ", "ﻸ"), "إ": ("ﻹ", "ﻺ")}
_RTL = re.compile(r"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_ZWNJ = "\u200c"


def _joins_next(ch):
    f = _F.get(ch)
    return bool(f and f[2])


def _joins_prev(ch):
    f = _F.get(ch)
    return bool(f and f[1])


def reshape(text: str) -> str:
    out = []
    chars = list(text)
    i = 0
    while i < len(chars):
        c = chars[i]
        if c not in _F:
            out.append(c); i += 1; continue
        prev = chars[i - 1] if i > 0 else ""
        jp = _joins_next(prev) and prev != _ZWNJ
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if c == "ل" and nxt in _LAM_ALEF:
            out.append(_LAM_ALEF[nxt][1 if jp else 0]); i += 2; continue
        jn = _joins_next(c) and _joins_prev(nxt)
        iso, fin, ini, med = _F[c]
        if jp and jn:
            out.append(med)
        elif jp:
            out.append(fin or iso)
        elif jn:
            out.append(ini)
        else:
            out.append(iso)
        i += 1
    return "".join(ch for ch in out if ch != _ZWNJ)


_LTR_CH = r"A-Za-z0-9\.\,\%\+\-/:=_#²³°×·'\*\^"
_LTR_RUN = re.compile(
    r"(?:[A-Za-z0-9][" + _LTR_CH + r"]*[A-Za-z0-9%²³]|[A-Za-z0-9])"
    r"(?:(?:\s+|\s*[=<>≈\-\+\(\)\[\]]\s*)(?:[A-Za-z0-9][" + _LTR_CH + r"]*[A-Za-z0-9%²³]|[A-Za-z0-9]))*\)?")
_MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "«": "»", "»": "«", "<": ">", ">": "<"}


def _visual(text: str) -> str:
    """Base-RTL visual ordering: RTL characters reversed (brackets mirrored); runs of
    latin letters/numbers (incl. inner operators such as 'x = 44.82', 'R² = 0.99')
    are kept left-to-right as one unit."""
    tokens, i = [], 0
    while i < len(text):
        m = _LTR_RUN.match(text, i)
        if m and m.end() > i:
            run = m.group(0)
            if run.endswith(")") and run.count("(") < run.count(")"):
                run = run[:-1]
            tokens.append(run); i += len(run)
        else:
            tokens.append(text[i]); i += 1
    out = []
    for t in reversed(tokens):
        out.append(_MIRROR.get(t, t) if len(t) == 1 else t)
    return "".join(out)


def fa(text: str) -> str:
    """Return a string that renders correctly in non-shaping engines. Latin-only text is unchanged."""
    if not text or not _RTL.search(text):
        return text
    try:
        import arabic_reshaper  # type: ignore
        from bidi.algorithm import get_display  # type: ignore
        return get_display(arabic_reshaper.reshape(text))
    except Exception:  # noqa: BLE001
        return _visual(reshape(text))
