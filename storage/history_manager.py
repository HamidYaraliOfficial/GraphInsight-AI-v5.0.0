"""Undo/redo over project snapshots stored in SQLite."""
from __future__ import annotations

from models.data_models import Project, now_iso
from storage.database import Database


class HistoryManager:
    """Linear history with a cursor. Any new action after an undo discards the redo branch."""

    def __init__(self, db: Database, project_id: str):
        self.db = db
        self.pid = project_id
        self.ids = [h["id"] for h in db.list_history(project_id)]
        self.cursor = len(self.ids) - 1

    def record(self, project: Project, action: str) -> None:
        if self.cursor < len(self.ids) - 1:
            self.ids = self.ids[:self.cursor + 1]
        hid = self.db.push_history(self.pid, now_iso(), action, project.to_dict())
        self.ids.append(hid)
        self.cursor = len(self.ids) - 1

    @property
    def can_undo(self) -> bool:
        return self.cursor > 0

    @property
    def can_redo(self) -> bool:
        return self.cursor < len(self.ids) - 1

    def undo(self) -> Project | None:
        if not self.can_undo:
            return None
        self.cursor -= 1
        d = self.db.get_history(self.ids[self.cursor])
        return Project.from_dict(d) if d else None

    def redo(self) -> Project | None:
        if not self.can_redo:
            return None
        self.cursor += 1
        d = self.db.get_history(self.ids[self.cursor])
        return Project.from_dict(d) if d else None

    def entries(self) -> list[dict]:
        return self.db.list_history(self.pid)
