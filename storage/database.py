"""SQLite storage. Projects are stored as JSON documents + image blobs, with an index
table for listing/search and a history table for undo/redo snapshots."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager

from config.settings import DB_PATH

_LOCK = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT, created_at TEXT, modified_at TEXT, status TEXT,
    chart_type TEXT, n_series INTEGER, n_points INTEGER, n_fits INTEGER, data TEXT
);
CREATE TABLE IF NOT EXISTS images (
    project_id TEXT, kind TEXT, png BLOB, PRIMARY KEY (project_id, kind)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, created_at TEXT, action TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, created_at TEXT, kind TEXT, path TEXT
);
CREATE INDEX IF NOT EXISTS idx_hist ON history(project_id, id);
"""


class Database:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        with self.conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def conn(self):
        with _LOCK:
            con = sqlite3.connect(self.path, timeout=30)
            con.row_factory = sqlite3.Row
            try:
                yield con
                con.commit()
            finally:
                con.close()

    # projects
    def save_project(self, d: dict, counts: dict) -> None:
        with self.conn() as c:
            c.execute("INSERT OR REPLACE INTO projects VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (d["id"], d["name"], d["created_at"], d["modified_at"], d.get("status"),
                       d.get("chart", {}).get("chart_type"), counts["series"], counts["points"], counts["fits"],
                       json.dumps(d, ensure_ascii=False, default=_json_default)))

    def load_project(self, pid: str) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT data FROM projects WHERE id=?", (pid,)).fetchone()
        return json.loads(r["data"]) if r else None

    def list_projects(self, search: str = "") -> list[dict]:
        q = "SELECT id,name,created_at,modified_at,status,chart_type,n_series,n_points,n_fits FROM projects"
        args = ()
        if search:
            q += " WHERE name LIKE ? OR chart_type LIKE ?"
            args = (f"%{search}%", f"%{search}%")
        q += " ORDER BY modified_at DESC"
        with self.conn() as c:
            return [dict(r) for r in c.execute(q, args).fetchall()]

    def delete_project(self, pid: str) -> None:
        with self.conn() as c:
            for t in ("projects", "images", "history", "reports"):
                c.execute(f"DELETE FROM {t} WHERE {'id' if t == 'projects' else 'project_id'}=?", (pid,))  # noqa: S608

    # images
    def save_image(self, pid: str, kind: str, png: bytes) -> None:
        with self.conn() as c:
            c.execute("INSERT OR REPLACE INTO images VALUES (?,?,?)", (pid, kind, png))

    def load_image(self, pid: str, kind: str) -> bytes | None:
        with self.conn() as c:
            r = c.execute("SELECT png FROM images WHERE project_id=? AND kind=?", (pid, kind)).fetchone()
        return bytes(r["png"]) if r else None

    def image_kinds(self, pid: str) -> list[str]:
        with self.conn() as c:
            return [r["kind"] for r in c.execute("SELECT kind FROM images WHERE project_id=?", (pid,))]

    # history
    def push_history(self, pid: str, created_at: str, action: str, d: dict, keep: int = 50) -> int:
        with self.conn() as c:
            cur = c.execute("INSERT INTO history(project_id,created_at,action,data) VALUES (?,?,?,?)",
                            (pid, created_at, action, json.dumps(d, ensure_ascii=False, default=_json_default)))
            c.execute("DELETE FROM history WHERE project_id=? AND id NOT IN "
                      "(SELECT id FROM history WHERE project_id=? ORDER BY id DESC LIMIT ?)", (pid, pid, keep))
            return int(cur.lastrowid)

    def list_history(self, pid: str) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute(
                "SELECT id, created_at, action FROM history WHERE project_id=? ORDER BY id", (pid,))]

    def get_history(self, hid: int) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT data FROM history WHERE id=?", (hid,)).fetchone()
        return json.loads(r["data"]) if r else None

    def add_report(self, pid: str, created_at: str, kind: str, path: str) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO reports(project_id,created_at,kind,path) VALUES (?,?,?,?)", (pid, created_at, kind, path))

    def list_reports(self, pid: str | None = None) -> list[dict]:
        with self.conn() as c:
            if pid:
                return [dict(r) for r in c.execute("SELECT * FROM reports WHERE project_id=? ORDER BY id DESC", (pid,))]
            return [dict(r) for r in c.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 200")]

    def stats(self) -> dict:
        with self.conn() as c:
            r = c.execute("SELECT COUNT(*) n, COALESCE(SUM(n_series),0) s, COALESCE(SUM(n_points),0) p, "
                          "COALESCE(SUM(n_fits),0) f FROM projects").fetchone()
            imgs = c.execute("SELECT COUNT(*) FROM images WHERE kind='original'").fetchone()[0]
            charts = c.execute("SELECT COUNT(*) FROM projects WHERE chart_type IS NOT NULL AND chart_type!='unknown'").fetchone()[0]
            reps = c.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
        return {"projects": r["n"], "images": imgs, "charts": charts, "series": r["s"], "points": r["p"], "fits": r["f"], "reports": reps}


def _json_default(o):
    import numpy as np
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return str(o)
