"""Worker project-quota claim integration tests (requires PostgreSQL)."""

from __future__ import annotations

import json
import os
import unittest
import uuid
from contextlib import contextmanager
from unittest import mock

import psycopg
from psycopg.rows import dict_row

from tests.support.env_gate import env_gated
from services.scheduler.project_quota import PostgresProjectQuotaStore

DSN = os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN") or ""


@env_gated(bool(DSN), "PostgreSQL DSN not configured")
class WorkerQuotaClaimPGTest(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = "worker_quota_" + uuid.uuid4().hex[:12]
        self.patch = mock.patch(
            "services.scheduler.worker.core_connection",
            side_effect=self._connection,
        )
        self.patch.start()
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'CREATE SCHEMA "{self.schema}"')
            pg.execute(f'SET search_path TO "{self.schema}"')
            pg.execute(
                "CREATE TABLE agent_tasks ("
                "task_id text PRIMARY KEY, run_id text NOT NULL, mode text NOT NULL, "
                "type text NOT NULL, status text NOT NULL, "
                "input_json jsonb NOT NULL DEFAULT '{}'::jsonb, "
                "claimed_by text, lease_until timestamptz, "
                "attempts integer NOT NULL DEFAULT 0, "
                "created_at timestamptz NOT NULL DEFAULT now(), "
                "updated_at timestamptz NOT NULL DEFAULT now())"
            )
            pg.execute(
                "CREATE TABLE project_quotas ("
                "project_id text PRIMARY KEY, "
                "max_queued integer NOT NULL DEFAULT 0, "
                "max_running integer NOT NULL DEFAULT 0, "
                "priority integer NOT NULL DEFAULT 5, "
                "task_type_limits jsonb NOT NULL DEFAULT '{}'::jsonb, "
                "updated_by text NOT NULL DEFAULT '', "
                "updated_at timestamptz NOT NULL DEFAULT now())"
            )

    def tearDown(self) -> None:
        self.patch.stop()
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'DROP SCHEMA IF EXISTS "{self.schema}" CASCADE')  # sql_guard: allow

    def _connection(self):
        @contextmanager
        def context():
            pg = psycopg.connect(DSN, row_factory=dict_row)
            try:
                pg.execute(f'SET search_path TO "{self.schema}"')
                yield pg
                pg.commit()
            except Exception:
                pg.rollback()
                raise
            finally:
                pg.close()

        return context()

    def _insert_task(
        self,
        pg,
        task_id: str,
        *,
        project_id: str = "",
        task_type: str = "paper_analysis",
        status: str = "queued",
        priority: int | str = 5,
    ) -> None:
        payload: dict[str, object] = {"priority": priority}
        if project_id:
            payload["project_id"] = project_id
        pg.execute(
            "INSERT INTO agent_tasks"
            "(task_id,run_id,mode,type,status,input_json) "
            "VALUES (%s,%s,'research',%s,%s,%s::jsonb)",
            (task_id, f"run_{task_id}", task_type, status, json.dumps(payload)),
        )

    def test_max_running_claim_skips_blocked_project(self) -> None:
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'SET search_path TO "{self.schema}"')
            pg.execute(
                "INSERT INTO project_quotas(project_id,max_running,priority) "
                "VALUES ('p1',1,5)"
            )
            self._insert_task(pg, "r1", project_id="p1", status="running")
            self._insert_task(pg, "q1", project_id="p1", priority=0)
            self._insert_task(pg, "q2", project_id="p2", priority=5)

        from services.scheduler.worker import claim

        first = claim("w1")
        second = claim("w1")
        self.assertEqual(first["task_id"], "q2")
        self.assertIsNone(second)

    def test_task_type_limit_claim_skips_only_limited_type(self) -> None:
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'SET search_path TO "{self.schema}"')
            pg.execute(
                "INSERT INTO project_quotas(project_id,max_running,priority,task_type_limits) "
                "VALUES ('p3',0,5,%s::jsonb)",
                (json.dumps({"paper_analysis": 1}),),
            )
            self._insert_task(
                pg, "r3", project_id="p3", task_type="paper_analysis", status="running",
            )
            self._insert_task(
                pg, "q3", project_id="p3", task_type="paper_analysis", priority=0,
            )
            self._insert_task(
                pg, "q4", project_id="p3", task_type="code_rag", priority=5,
            )

        from services.scheduler.worker import claim

        row = claim("w2")
        self.assertEqual(row["task_id"], "q4")

    def test_priority_aliases_order_claim_selection(self) -> None:
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'SET search_path TO "{self.schema}"')
            self._insert_task(pg, "low", priority="low")
            self._insert_task(pg, "normal", priority="normal")
            self._insert_task(pg, "high", priority="high")

        from services.scheduler.worker import claim

        self.assertEqual(claim("w3")["task_id"], "high")
        self.assertEqual(claim("w3")["task_id"], "normal")
        self.assertEqual(claim("w3")["task_id"], "low")

    def test_project_quota_counts_aggregate_by_status_and_type(self) -> None:
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute(f'SET search_path TO "{self.schema}"')
            self._insert_task(
                pg, "r1", project_id="p1", task_type="paper_analysis", status="running",
            )
            self._insert_task(
                pg, "r2", project_id="p1", task_type="code_rag", status="running",
            )
            self._insert_task(
                pg, "q1", project_id="p1", task_type="paper_analysis", status="queued",
            )
            self._insert_task(
                pg, "q2", project_id="p2", task_type="paper_analysis", status="queued",
            )

        with mock.patch(
            "services.scheduler.project_quota.core_connection",
            side_effect=self._connection,
        ):
            counts = PostgresProjectQuotaStore().counts("p1")
        self.assertEqual(counts["queued"], 1)
        self.assertEqual(counts["running"], 2)
        self.assertEqual(
            counts["running_by_type"],
            {"paper_analysis": 1, "code_rag": 1},
        )


if __name__ == "__main__":
    unittest.main()
