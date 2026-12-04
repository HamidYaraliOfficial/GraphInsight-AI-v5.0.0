
import ast
import json
import re
from pathlib import Path

from i18n import LANGUAGES, _norm, set_language, t

ROOT = Path(__file__).resolve().parent.parent


def test_languages_and_direction():
    assert set(LANGUAGES) == {"fa", "en", "zh"}
    assert LANGUAGES["fa"]["dir"] == "rtl" and LANGUAGES["en"]["dir"] == "ltr" and LANGUAGES["zh"]["dir"] == "ltr"


def test_every_ui_string_is_translated():
    en = {_norm(k) for k in json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))}
    zh = {_norm(k) for k in json.loads((ROOT / "i18n" / "zh.json").read_text(encoding="utf-8"))}
    files = [ROOT / "app.py", *(ROOT / "dashboard").rglob("*.py")]
    missing = set()
    for f in files:
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "t" and n.args and isinstance(n.args[0], ast.Constant):
                k = n.args[0].value
                if re.search(r"[\u0600-\u06FF]", k) and (_norm(k) not in en or _norm(k) not in zh):
                    missing.add(k)
    assert not missing, sorted(missing)[:10]


def test_placeholders():
    set_language("en")
    assert t("{} نقطه", 5) == "5 points"
    set_language("zh")
    assert "5" in t("{} نقطه", 5)
    set_language("fa")
    assert t("{} نقطه", 5) == "5 نقطه"


def test_navigation_and_dynamic_labels_translated():
    import re as _re
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    labels = _re.findall(r'"\w+": \("([^"]+)", ', src)
    assert len(labels) >= 10
    for lang in ("en", "zh"):
        set_language(lang)
        for lb in labels:
            assert not _re.search(r"[\u0600-\u06FF]", t(lb)), (lang, lb)
        for k in ("مقایسه منحنی\u200cها", "مقایسه منحنیها", "🌙 حالت تیره", "تبدیل تصویر نمودار علمی به داده عددی، معادله، تحلیل آماری و گزارش پژوهشی"):
            assert not _re.search(r"[\u0600-\u06FF]", t(k)), (lang, k)
    set_language("fa")
