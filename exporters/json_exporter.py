"""Full JSON export — re-loadable project (data, calibration, settings, analysis)."""
from __future__ import annotations

import json

from config.settings import APP_NAME, VERSION
from storage.database import _json_default


def project_json(project, include_traces: bool = True) -> bytes:
    d = project.to_dict()
    if not include_traces:
        for s in d["series"]:
            s["trace"] = []
    doc = {"format": "GraphInsightAI-project", "version": 1, "app": APP_NAME, "app_version": VERSION, "project": d}
    return json.dumps(doc, ensure_ascii=False, indent=1, default=_json_default).encode("utf-8")


def load_project_json(data: bytes):
    from models.data_models import Project
    doc = json.loads(data.decode("utf-8"))
    if doc.get("format") != "GraphInsightAI-project":
        raise ValueError("Not a GraphInsight AI JSON project")
    return Project.from_dict(doc["project"])
