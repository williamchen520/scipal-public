"""Durable production inbox for external async agent results (P0.12)."""
from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any, Callable

from services.agents.contracts import AgentResult
from services.db.pg_pool import core_connection
from services.runtime.agent_loop import AsyncResultInbox, TaskAttempt, TaskResult


class DurableAsyncResultInbox(AsyncResultInbox):
    """PostgreSQL-backed inbox with the same callback contract as AsyncResultInbox."""

    def __init__(self, connection_factory: Callable[[], Any] | None = None) -> None:
        super().__init__()
        self.connection_factory = connection_factory

    def _connection(self) -> Any:
        return (self.connection_factory or core_connection)()

    def register(self, job_id: str, task_id: str, agent_id: str) -> None:
        with self._connection() as pg:
            pg.execute(
                "INSERT INTO agent_async_jobs (job_id,task_id,agent_id) "
                "VALUES (%s,%s,%s) ON CONFLICT (job_id) DO NOTHING",
                (job_id, task_id, agent_id),
            )
            pg.commit()

    def pending(self) -> list[str]:
        with self._connection() as pg:
            rows = pg.execute(
                "SELECT job_id FROM agent_async_jobs WHERE status='pending' "
                "ORDER BY job_id"
            ).fetchall()
        return [str(row["job_id"]) for row in rows]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._connection() as pg:
            row = pg.execute(
                "SELECT * FROM agent_async_jobs WHERE job_id=%s", (job_id,)
            ).fetchone()
        return dict(row) if row else None

    def _task_result(self, row: dict[str, Any]) -> TaskResult:
        raw = row.get("result_json")
        if isinstance(raw, str):
            raw = json.loads(raw)
        result = AgentResult.from_dict(raw) if raw else None
        error = str(row.get("error") or "")
        if row.get("status") == "completed":
            status = "succeeded"
        elif row.get("status") == "cancelled":
            status = "cancelled"
        else:
            status = "failed"
            error = error or "async job failed"
        attempt = TaskAttempt(
            1, str(row.get("agent_id") or ""), status, result=result, error=error
        )
        return TaskResult(
            str(row.get("task_id") or ""),
            status,
            (attempt,),
            result=result,
            async_job_id=str(row.get("job_id") or ""),
            error=error,
        )

    def poll(self, job_id: str) -> TaskResult | None:
        row = self.get_job(job_id)
        if row is None:
            raise KeyError(f"unknown async job: {job_id}")
        if row.get("status") == "pending":
            return None
        return self._task_result(row)

    def complete(
        self,
        job_id: str,
        *,
        result: AgentResult | None = None,
        error: str = "",
    ) -> TaskResult:
        with self._connection() as pg:
            row = pg.execute(
                "SELECT * FROM agent_async_jobs WHERE job_id=%s FOR UPDATE",
                (job_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"unknown async job: {job_id}")
            row = dict(row)
            if row.get("status") != "pending":
                return self._task_result(row)
            if result is None:
                status = "failed"
                error = error or "async job returned no result"
            elif result.status == "completed":
                status = "completed"
            elif result.status == "cancelled":
                status = "cancelled"
            else:
                status = "failed"
                error = error or result.error or "async job failed"
            result_json = (
                json.dumps(asdict(result), ensure_ascii=False) if result else None
            )
            updated = pg.execute(
                "UPDATE agent_async_jobs SET status=%s,result_json=%s::jsonb,"
                "error=%s,completed_at=now() WHERE job_id=%s RETURNING *",
                (status, result_json, error, job_id),
            ).fetchone()
            pg.commit()
        return self._task_result(dict(updated))
