"""Consume explicitly retried Operation rows.

An explicit Operation retry resets failed -> requested. This helper finds
requested external operations linked to failed experiment runs, clears the
failed runner handle, and requeues those runs so the normal run worker can
dispatch them again. Site-scoped operations are excluded here.
"""
from __future__ import annotations

from typing import Any

from services.db.pg_pool import core_connection


def requeue_retried_runs(limit: int = 100) -> int:
    bounded = max(1, min(int(limit), 1000))
    with core_connection() as pg:
        rows = pg.execute(
            """
            WITH retried AS (
                SELECT r.run_id
                FROM runtime_operations o
                JOIN experiment_runs r
                  ON r.run_id = o.task_id
                 AND r.workspace_id = o.workspace_id
                WHERE o.status = 'requested'
                  AND o.effect_class = 'external_side_effect'
                  AND o.idempotency_key NOT LIKE 'site:%'
                  AND r.status = 'failed'
                ORDER BY o.updated_at
                LIMIT %s
            )
            UPDATE experiment_runs r
            SET status = 'queued',
                runner_job_id = NULL,
                lease_until = NULL,
                claimed_by = '',
                error_code = NULL,
                error_message = NULL,
                ended_at = NULL,
                updated_at = now()::text
            FROM retried
            WHERE r.run_id = retried.run_id
            RETURNING r.run_id
            """,
            (bounded,),
        ).fetchall()
        pg.commit()
    return len(rows or [])
