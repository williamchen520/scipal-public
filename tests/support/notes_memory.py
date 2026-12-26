"""In-memory notes service for tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from tests.support.paper_memory import MemoryPaperStore


_NOTES: dict[str, dict[str, dict]] = {}


def _notes(db_path) -> dict[str, dict]:
    return _NOTES.setdefault(str(Path(db_path)), {})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_notes(
    workspace_id: str,
    user_id: str,
    *,
    paper_id: str | None = None,
    db_path=None,
):
    rows = [
        dict(row)
        for row in _notes(db_path).values()
        if row["workspace_id"] == workspace_id and row["user_id"] == user_id
    ]
    if paper_id:
        rows = [row for row in rows if row.get("paper_id") == paper_id]
    rows.sort(key=lambda row: (row["updated_at"], row["note_id"]), reverse=True)
    return rows


def create_note(
    workspace_id: str,
    user_id: str,
    content: str,
    *,
    paper_id: str | None = None,
    para_id: str | None = None,
    db_path=None,
) -> dict:
    content = (content or "").strip()
    if not content:
        raise ValueError("content is required")
    if paper_id:
        store = MemoryPaperStore(db_path)
        if not store.in_workspace(paper_id, workspace_id):
            raise PermissionError("paper not found in workspace")
    note_id = f"note_{uuid.uuid4().hex}"
    now = _now()
    row = {
        "note_id": note_id,
        "user_id": user_id,
        "workspace_id": workspace_id,
        "paper_id": paper_id,
        "para_id": para_id,
        "content": content,
        "created_at": now,
        "updated_at": now,
    }
    _notes(db_path)[note_id] = row
    return {
        key: row[key]
        for key in ("note_id", "paper_id", "para_id", "content", "created_at", "updated_at")
    }


def update_note(
    note_id: str,
    workspace_id: str,
    user_id: str,
    content: str,
    *,
    db_path=None,
) -> dict | None:
    content = (content or "").strip()
    if not content:
        raise ValueError("content is required")
    row = _notes(db_path).get(note_id)
    if not row or row["workspace_id"] != workspace_id or row["user_id"] != user_id:
        return None
    row["content"] = content
    row["updated_at"] = _now()
    return {
        key: row[key]
        for key in ("note_id", "paper_id", "para_id", "content", "created_at", "updated_at")
    }


def delete_note(note_id: str, workspace_id: str, user_id: str, *, db_path=None) -> bool:
    row = _notes(db_path).get(note_id)
    if not row or row["workspace_id"] != workspace_id or row["user_id"] != user_id:
        return False
    _notes(db_path).pop(note_id, None)
    return True
