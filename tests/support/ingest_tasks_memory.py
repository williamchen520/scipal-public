"""In-memory ingest task store for tests."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, Optional


_STORES: Dict[str, Dict[str, Dict[str, Any]]] = {}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class MemoryTaskStore:
    def __init__(self, db_path) -> None:
        self.db_path = str(Path(db_path))
        self._tasks = _STORES.setdefault(self.db_path, {})

    def create(
        self,
        task_id: str,
        *,
        total: int,
        batch_size: int,
        pmc_ids: str,
        requested_by: str = "system",
        workspace_id: str = "ws_default",
    ) -> None:
        now = _now()
        self._tasks[task_id] = {
            "task_id": task_id,
            "status": "queued",
            "total": total,
            "processed": 0,
            "imported": 0,
            "failed": 0,
            "batch_size": batch_size,
            "current": None,
            "error": None,
            "pmc_ids": pmc_ids,
            "cancel_requested": 0,
            "created_at": now,
            "updated_at": now,
            "requested_by": requested_by,
            "workspace_id": workspace_id,
        }

    def get(self, task_id: str, workspace_id: str | None = None) -> Optional[Dict[str, Any]]:
        row = self._tasks.get(task_id)
        if row is None:
            return None
        if workspace_id and row.get("workspace_id") != workspace_id:
            return None
        return dict(row)

    def set(self, task_id: str, **fields: Any) -> None:
        row = self._tasks.get(task_id)
        if row is None:
            return
        row.update(fields)
        row["updated_at"] = _now()

    def cancel(self, task_id: str, workspace_id: str | None = None) -> bool:
        row = self._tasks.get(task_id)
        if row is None:
            return False
        if workspace_id and row.get("workspace_id") != workspace_id:
            return False
        row["cancel_requested"] = 1
        row["updated_at"] = _now()
        return True

    def cancelled(self, task_id: str) -> bool:
        row = self._tasks.get(task_id)
        return bool(row and row.get("cancel_requested"))
