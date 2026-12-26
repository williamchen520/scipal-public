"""In-memory review repository for tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


_REVIEWS: dict[str, dict[str, dict[str, Any]]] = {}


def _reviews(db_path) -> dict[str, dict[str, Any]]:
    return _REVIEWS.setdefault(str(Path(db_path)), {})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _load(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


class MemoryReviewRepository:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def ensure_schema(self) -> None:
        _reviews(self.db_path)

    def save(
        self,
        *,
        review_id: str,
        topic: str,
        markdown: str,
        run_id: str | None = None,
        stats: Mapping[str, Any] | None = None,
        references: list[dict[str, Any]] | None = None,
        warnings: list[str] | None = None,
        guard: Mapping[str, Any] | None = None,
        created_at: str | None = None,
    ) -> str:
        _reviews(self.db_path)[review_id] = {
            "review_id": review_id,
            "run_id": run_id,
            "topic": topic,
            "markdown": markdown,
            "stats": dict(stats or {}),
            "references": list(references or []),
            "warnings": list(warnings or []),
            "guard": dict(guard) if guard is not None else None,
            "created_at": created_at or _now(),
            "workspace_id": "ws_default",
        }
        return review_id

    def get(self, review_id: str, workspace_id: str = "") -> dict[str, Any] | None:
        row = _reviews(self.db_path).get(review_id)
        if not row:
            return None
        if workspace_id and row["workspace_id"] != workspace_id:
            return None
        return {**row}

    def list(self, limit: int = 20, workspace_id: str = "") -> list[dict[str, Any]]:
        rows = list(_reviews(self.db_path).values())
        if workspace_id:
            rows = [row for row in rows if row["workspace_id"] == workspace_id]
        rows.sort(key=lambda row: row["created_at"], reverse=True)
        return [{**row} for row in rows[: max(1, limit)]]
