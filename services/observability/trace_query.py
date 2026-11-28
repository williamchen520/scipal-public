"""Read-only trace database query helpers (B7 Phase 3)."""
from __future__ import annotations

import os
from typing import Any

import psycopg
from psycopg.rows import dict_row


def _dsn() -> str:
    return (
        os.environ.get("SCIPAL_TRACE_READER_DSN", "").strip()
        or os.environ.get("SCIPAL_TRACE_DSN", "").strip()
    )


def _query(where: str, value: str, limit: int) -> list[dict[str, Any]]:
    dsn = _dsn()
    if not dsn:
        raise RuntimeError("SCIPAL_TRACE_READER_DSN/SCIPAL_TRACE_DSN is not configured")
    with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as conn:
        rows = conn.execute(
            f"SELECT event_id,trace_id,span_id,parent_span_id,task_id,run_id,service,name,"
            f"kind,status,started_at,duration_ms,attributes FROM trace_events "
            f"WHERE {where}=%s ORDER BY started_at LIMIT %s",
            (value, max(1, min(limit, 1000))),
        ).fetchall()
    return rows


def query_task(task_id: str, limit: int = 500) -> dict[str, Any]:
    return summarize(_query("task_id", task_id, limit), "task_id", task_id)


def query_trace(trace_id: str, limit: int = 500) -> dict[str, Any]:
    return summarize(_query("trace_id", trace_id, limit), "trace_id", trace_id)


def summarize(rows: list[dict[str, Any]], key: str = "", value: str = "") -> dict[str, Any]:
    errors = [row for row in rows if row.get("status") == "error"]
    services = sorted({str(row.get("service") or "") for row in rows if row.get("service")})
    return {
        key or "key": value,
        "events": len(rows),
        "errors": len(errors),
        "services": services,
        "first_at": rows[0]["started_at"].isoformat() if rows else None,
        "last_at": rows[-1]["started_at"].isoformat() if rows else None,
        "duration_ms": sum(int(row.get("duration_ms") or 0) for row in rows),
        "rows": rows,
    }
