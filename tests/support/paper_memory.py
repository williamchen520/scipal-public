"""In-memory paper store and registry for tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any


_PAPERS: dict[str, dict[str, dict[str, Any]]] = {}


def _papers(db_path) -> dict[str, dict[str, Any]]:
    return _PAPERS.setdefault(str(Path(db_path)), {})


def register_paper(
    paper_id: str, filename: str, *, workspace_id: str | None = None, db_path
) -> None:
    _papers(db_path)[paper_id] = {
        "paper_id": paper_id,
        "filename": filename,
        "workspace_id": workspace_id,
    }


class MemoryPaperStore:
    def __init__(self, db_path) -> None:
        self._db_path = db_path

    def exists(self, paper_id: str) -> bool:
        return paper_id in _papers(self._db_path)

    def filename(self, paper_id: str):
        row = _papers(self._db_path).get(paper_id)
        return {"filename": row["filename"]} if row else None

    def assign_workspace(self, paper_id: str, workspace_id: str) -> None:
        row = _papers(self._db_path).get(paper_id)
        if row:
            row["workspace_id"] = workspace_id

    def supplementary_counts(self) -> dict:
        return {}

    def in_workspace(self, paper_id: str, workspace_id: str) -> bool:
        row = _papers(self._db_path).get(paper_id)
        if not row:
            return False
        return row["workspace_id"] is None or row["workspace_id"] == workspace_id
