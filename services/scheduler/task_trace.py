"""S9 task-level JSONL trace. No scheduler state lives here."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path("logs") / "scheduler" / "tasks"
RETENTION_DAYS = 30
_writes = 0


def _path(task_id: str, root: Path | None = None) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", task_id)
    return (root or ROOT) / f"{safe}.jsonl"


def trace_event(
    task_id: str,
    event: str,
    *,
    run_id: str = "",
    plugin_id: str = "",
    correlation_id: str = "",
    worker: str = "",
    status: str = "",
    duration_ms: int | None = None,
    error: str = "",
    extra: dict[str, Any] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    row = {
        "at": datetime.now(timezone.utc).isoformat(),
        "task_id": task_id,
        "run_id": run_id,
        "plugin_id": plugin_id,
        "correlation_id": correlation_id or run_id or task_id,
        "event": event,
        "worker": worker,
        "status": status,
        "duration_ms": duration_ms,
        "error": error[:500],
        "extra": extra or {},
    }
    path = _path(task_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def prune_old(root: Path | None = None, days: int = RETENTION_DAYS) -> int:
    """Delete task traces older than the retention window."""
    base = root or ROOT
    if not base.exists():
        return 0
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    removed = 0
    for path in base.glob("*.jsonl"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def reconstruct(task_id: str, root: Path | None = None) -> dict[str, Any]:
    path = _path(task_id, root)
    events: list[dict[str, Any]] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(json.loads(line))
    transitions = []
    last = None
    for event in events:
        status = str(event.get("status") or "")
        if status and status != last:
            transitions.append({"at": event["at"], "status": status, "event": event["event"]})
            last = status
    first = events[0]["at"] if events else None
    last_at = events[-1]["at"] if events else None
    return {
        "task_id": task_id,
        "path": str(path),
        "events": events,
        "transitions": transitions,
        "first_at": first,
        "last_at": last_at,
        "last_status": last,
    }
