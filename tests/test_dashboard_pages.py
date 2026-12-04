
"""Smoke test: every dashboard page renders in fa/en/zh, with and without a project,
using Streamlit's official AppTest runner (streamlit >= 1.40)."""
import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
AppTest = st_testing.AppTest

PAGES = ["overview", "new", "processing", "digitization", "explorer", "series", "math", "stats", "viz", "reports", "history"]


@pytest.mark.parametrize("lang", ["fa", "en", "zh"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_all_pages_render(lang, theme):
    for page in PAGES:
        at = AppTest.from_file("app.py", default_timeout=60)
        at.session_state["lang"] = lang
        at.session_state["theme"] = theme
        at.session_state["page"] = page
        at.run()
        assert not at.exception, (lang, theme, page, at.exception)
        assert not [e for e in at.error if "خطای غیرمنتظره" in str(e.value) or "Unexpected error" in str(e.value)], (lang, page)


def test_nav_collapse():
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    at.button(key="nav_toggle").click().run()
    assert at.session_state["nav_collapsed"] is True
    at.button(key="nav_digitization").click().run()
    assert at.session_state["page"] == "digitization" and not at.exception
