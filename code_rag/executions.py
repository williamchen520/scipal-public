"""Sandbox execution audit events (code_rag.execution_events)."""

from __future__ import annotations

import uuid
from typing import Any

import psycopg


def record_execution(
    *,
    dsn: str,
    library_id: str,
    proposal_id: str = "",
    status: str = "",
    exit_code: int | None = None,
    duration_seconds: float | None = None,
    test_module: str = "",
    image: str = "",
    workspace_id: str = "",
    error: str = "",
) -> str:
    execution_id = uuid.uuid4().hex
    with psycopg.connect(dsn) as conn:
        conn.execute(
            "INSERT INTO code_rag.execution_events "
            "(execution_id,library_id,proposal_id,status,exit_code,duration_seconds,"
            "test_module,image,workspace_id,error) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                execution_id, library_id, proposal_id[:128], status[:32],
                exit_code, duration_seconds, test_module[:200], image[:300],
                workspace_id[:128], error[:1000],
            ),
        )
        conn.commit()
    return execution_id


def list_executions(*, dsn: str, library_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT execution_id,created_at,library_id,proposal_id,status,exit_code,"
            "duration_seconds,test_module,image,workspace_id,error "
            "FROM code_rag.execution_events WHERE library_id=%s "
            "ORDER BY created_at DESC LIMIT %s",
            (library_id, max(1, min(limit, 200))),
        ).fetchall()
    keys = ("execution_id", "created_at", "library_id", "proposal_id", "status",
            "exit_code", "duration_seconds", "test_module", "image", "workspace_id", "error")
    return [dict(zip(keys, row)) for row in rows]
