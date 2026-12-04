"""High-level project operations: create/open/save/copy/delete/export ZIP/import ZIP."""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
from PIL import Image

from models.data_models import Project, now_iso
from storage.database import Database, _json_default

FORMAT_VERSION = 1


def png_bytes(rgb: np.ndarray) -> bytes:
    b = io.BytesIO()
    Image.fromarray(rgb).save(b, format="PNG", optimize=True)
    return b.getvalue()


def png_to_rgb(data: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).copy()


def project_counts(p: Project) -> dict:
    nf = sum(len(r.get("fits", {}).get("ranked", [])) for r in p.analysis.get("math", {}).get("series", {}).values())
    return {"series": len(p.series), "points": p.total_points(), "fits": nf}


class ProjectManager:
    def __init__(self, db: Database | None = None):
        self.db = db or Database()

    def create(self, name: str, original_rgb: np.ndarray, meta: dict) -> Project:
        p = Project(name=name, image_meta=meta)
        p.add_log("project", f"Created from '{meta.get('file_name')}' ({meta.get('width_px')}×{meta.get('height_px')} px)")
        self.db.save_image(p.id, "original", png_bytes(original_rgb))
        self.save(p, "create")
        return p

    def save(self, p: Project, action: str | None = None) -> None:
        p.touch()
        d = p.to_dict()
        self.db.save_project(d, project_counts(p))
        if action:
            self.db.push_history(p.id, now_iso(), action, d)

    def open(self, pid: str) -> Project | None:
        d = self.db.load_project(pid)
        return Project.from_dict(d) if d else None

    def image(self, pid: str, kind: str = "original") -> np.ndarray | None:
        b = self.db.load_image(pid, kind)
        return png_to_rgb(b) if b else None

    def save_image(self, pid: str, kind: str, rgb: np.ndarray) -> None:
        self.db.save_image(pid, kind, png_bytes(rgb))

    def copy(self, pid: str, new_name: str | None = None) -> Project:
        p = self.open(pid)
        if p is None:
            raise KeyError(pid)
        d = p.to_dict()
        q = Project.from_dict(d)
        import uuid
        q.id = uuid.uuid4().hex[:12]
        q.name = new_name or f"{p.name} (copy)"
        q.created_at = now_iso()
        q.add_log("project", f"Copied from project {pid}")
        for k in self.db.image_kinds(pid):
            self.db.save_image(q.id, k, self.db.load_image(pid, k))
        self.save(q, "copy")
        return q

    def delete(self, pid: str) -> None:
        self.db.delete_project(pid)

    def list(self, search: str = "") -> list[dict]:
        return self.db.list_projects(search)

    def export_zip(self, pid: str) -> bytes:
        p = self.open(pid)
        if p is None:
            raise KeyError(pid)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("project.json", json.dumps({"format": "GraphInsightAI-project", "version": FORMAT_VERSION,
                                                   "project": p.to_dict()}, ensure_ascii=False, indent=1,
                                                  default=_json_default))
            for k in self.db.image_kinds(pid):
                z.writestr(f"images/{k}.png", self.db.load_image(pid, k))
        return buf.getvalue()

    def import_zip(self, data: bytes) -> Project:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if "project.json" not in names:
                raise ValueError("Not a GraphInsight AI project archive (project.json missing)")
            for n in names:
                if n.startswith("/") or ".." in n:
                    raise ValueError("Unsafe path in archive")
            meta = json.loads(z.read("project.json").decode("utf-8"))
            if meta.get("format") != "GraphInsightAI-project":
                raise ValueError("Unknown project format")
            p = Project.from_dict(meta["project"])
            if self.db.load_project(p.id):
                import uuid
                p.id = uuid.uuid4().hex[:12]
            for n in names:
                if n.startswith("images/") and n.endswith(".png"):
                    png = z.read(n)
                    Image.open(io.BytesIO(png)).verify()
                    self.db.save_image(p.id, n[7:-4], png)
        p.add_log("project", "Imported from ZIP archive")
        self.save(p, "import")
        return p
