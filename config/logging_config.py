"""Logging setup: rotating file log in ./logs plus console warnings."""
from __future__ import annotations

import logging
import logging.handlers

from config.settings import LOG_DIR

_CONFIGURED = False


def get_logger(name: str = "graphinsight") -> logging.Logger:
    global _CONFIGURED
    if not _CONFIGURED:
        root = logging.getLogger("graphinsight")
        root.setLevel(logging.INFO)
        try:
            fh = logging.handlers.RotatingFileHandler(
                LOG_DIR / "graphinsight.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
            root.addHandler(fh)
        except OSError:
            pass
        sh = logging.StreamHandler()
        sh.setLevel(logging.WARNING)
        sh.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        root.addHandler(sh)
        _CONFIGURED = True
    if not name.startswith("graphinsight"):
        name = f"graphinsight.{name}"
    return logging.getLogger(name)
