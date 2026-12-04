"""Session-state helpers shared by all dashboard pages."""
from __future__ import annotations

from i18n import t  # noqa: E402

import streamlit as st

from core.pipeline import ExtractionOptions
from storage.history_manager import HistoryManager
from storage.project_manager import ProjectManager


@st.cache_resource
def manager() -> ProjectManager:
    return ProjectManager()


def init():
    ss = st.session_state
    ss.setdefault("project", None)
    ss.setdefault("images", {})        # kind -> rgb
    ss.setdefault("work", {})          # pipeline working state (masks etc.)
    ss.setdefault("opt", ExtractionOptions())
    ss.setdefault("theme", "light")
    ss.setdefault("history", None)
    ss.setdefault("flash", [])
    ss.setdefault("page", "overview")
    ss.setdefault("batch_projects", [])
    ss.setdefault("batch_docs", None)
    ss.setdefault("batch_plain", None)
    ss.setdefault("smart_docs", None)


def project():
    return st.session_state.get("project")


def set_project(p, images: dict | None = None):
    st.session_state.project = p
    if images is not None:
        st.session_state.images = images
    st.session_state.work = {}
    st.session_state.history = HistoryManager(manager().db, p.id) if p else None


def save(action: str):
    p = project()
    if p is None:
        return
    manager().save(p)
    h = st.session_state.get("history")
    if h is None:
        h = st.session_state.history = HistoryManager(manager().db, p.id)
    h.record(p, action)


def flash(msg: str, kind: str = "success"):
    st.session_state.flash.append((kind, msg))


def show_flash():
    for kind, msg in st.session_state.flash:
        getattr(st, kind if kind in ("success", "info", "warning", "error") else "info")(msg)
    st.session_state.flash = []


def working_image():
    imgs = st.session_state.images
    return imgs.get("processed") if imgs.get("processed") is not None else imgs.get("original")


def require_project() -> bool:
    if project() is None:
        st.info(t('ابتدا یک تحلیل جدید بسازید یا پروژه\u200cای را از «تاریخچه پروژه\u200cها» باز کنید.'))
        return False
    return True


def ensure_images():
    """Load project images from DB when the session was restored."""
    p = project()
    if p is None:
        return
    imgs = st.session_state.images
    for k in ("original", "processed"):
        if imgs.get(k) is None:
            im = manager().image(p.id, k)
            if im is not None:
                imgs[k] = im
