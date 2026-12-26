"""E2E PostgreSQL audit sequence for parameter-level memory."""
from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated
import uuid

from services.audit.chain import verify_workspace
from services.db.pg_pool import core_connection
from services.runtime.parameter_memory import (
    ParameterMemoryRegistry,
    parameter_memory_hints,
)


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class ParameterMemoryE2EPGTest(unittest.TestCase):
    def test_memory_record_query_invalidate_and_audit(self) -> None:
        suffix = uuid.uuid4().hex[:8]
        workspace_id = f"ws_memory_e2e_{suffix}"
        memory_id = f"mem_e2e_{suffix}"
        registry = ParameterMemoryRegistry()
        row = registry.record(workspace_id, "e2e-human", {
            "memory_id": memory_id,
            "tool_id": "scanpy.qc",
            "tool_version": "1.0.0",
            "parameter_name": "min_genes",
            "value": 200,
            "dataset_id": "pbmc3k",
            "outcome": "success",
            "evidence_refs": [{"id": "e1"}],
            "conditions": {"dataset": "pbmc3k"},
        })
        self.assertEqual(row["memory_id"], memory_id)
        self.assertEqual(row["value"], 200)

        rows = registry.query(
            workspace_id, tool_id="scanpy.qc", parameter_name="min_genes",
            dataset_id="pbmc3k", outcome="success",
        )
        self.assertEqual([item["memory_id"] for item in rows], [memory_id])
        hints = parameter_memory_hints(
            workspace_id, "scanpy.qc", "pbmc3k", ["min_genes"], registry=registry,
        )
        self.assertEqual(hints[0]["memories"][0]["memory_id"], memory_id)

        expired_id = f"mem_expired_{suffix}"
        registry.record(workspace_id, "e2e-human", {
            "memory_id": expired_id,
            "tool_id": "scanpy.qc",
            "tool_version": "1.0.0",
            "parameter_name": "min_genes",
            "value": 300,
            "dataset_id": "pbmc3k",
            "outcome": "success",
        })
        expired = registry.expire(
            workspace_id, expired_id, "ttl elapsed", "e2e-human",
        )
        self.assertEqual(expired["status"], "expired")
        sweep_id = f"mem_sweep_{suffix}"
        registry.record(workspace_id, "e2e-human", {
            "memory_id": sweep_id,
            "tool_id": "scanpy.qc",
            "tool_version": "1.0.0",
            "parameter_name": "min_genes",
            "value": 400,
            "dataset_id": "pbmc3k",
            "outcome": "success",
            "expires_at": "2000-01-01T00:00:00+00:00",
        })
        swept = registry.sweep_expired(actor="e2e-sweeper")
        self.assertIn(sweep_id, [item["memory_id"] for item in swept])

        invalid = registry.invalidate(
            workspace_id, memory_id, "dataset changed", "e2e-human",
        )
        self.assertEqual(invalid["status"], "invalidated")
        self.assertEqual(registry.query(workspace_id), [])
        self.assertEqual(len(registry.query(workspace_id, include_invalid=True)), 3)

        with core_connection() as pg:
            chain = verify_workspace(pg, workspace_id)
            audit_rows = pg.execute(
                "SELECT action FROM public.audit_events WHERE workspace_id=%s",
                (workspace_id,),
            ).fetchall()
        actions = [str(item["action"]) for item in audit_rows]
        self.assertIn("code.parameter_memory.recorded", actions)
        self.assertIn("code.parameter_memory.invalidated", actions)
        self.assertIn("code.parameter_memory.expired", actions)
        self.assertTrue(chain["ok"], chain)


if __name__ == "__main__":
    unittest.main()
