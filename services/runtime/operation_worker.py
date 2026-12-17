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


def requeue_retried_site_jobs(limit: int = 100, min_age_seconds: int = 5) -> int:
    """Requeue failed site jobs for explicitly retried site operations.

    The age guard avoids racing a freshly reserved Operation while
    SiteJobRegistry.enqueue is still committing the original job.
    """
    bounded = max(1, min(int(limit), 1000))
    age = max(0, min(int(min_age_seconds), 3600))
    with core_connection() as pg:
        rows = pg.execute(
            """
            WITH candidates AS (
                SELECT DISTINCT ON (o.operation_id)
                    o.workspace_id, o.operation_id, sj.job_id
                FROM runtime_operations o
                JOIN site_jobs sj
                  ON sj.workspace_id = o.workspace_id
                 AND sj.bundle_json->'run_request'->>'idempotency_key'
                     = substring(o.idempotency_key from 6)
                WHERE o.status = 'requested'
                  AND o.idempotency_key LIKE 'site:%'
                  AND o.updated_at < now() - make_interval(secs => %s)
                  AND sj.status = 'failed'
                ORDER BY o.operation_id, sj.created_at
                LIMIT %s
            ),
            requeued AS (
                UPDATE site_jobs sj
                SET status = 'queued',
                    lease_owner = '',
                    lease_until = NULL,
                    result_json = '{}'::jsonb,
                    error_code = '',
                    error_message = '',
                    finished_at = NULL,
                    updated_at = now()
                FROM candidates
                WHERE sj.job_id = candidates.job_id
                RETURNING sj.job_id, candidates.workspace_id, candidates.operation_id
            )
            UPDATE runtime_operations o
            SET status = 'committed',
                receipt_json = jsonb_build_object('site_job_id', requeued.job_id),
                external_operation_id = requeued.job_id,
                updated_at = now()
            FROM requeued
            WHERE o.workspace_id = requeued.workspace_id
              AND o.operation_id = requeued.operation_id
            RETURNING requeued.job_id
            """,
            (age, bounded),
        ).fetchall()
        pg.commit()
    return len(rows or [])
