"""LOG-10: success/failure audit contracts for claims and arbitration (PG)."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated
import uuid
from datetime import datetime, timezone

from services.arbitration.service import ArbitrationService
from services.claims import pg_writes
from services.db.pg_pool import core_connection


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class AuditContractPGTests(unittest.TestCase):
    def _claim(self, actor: str) -> str:
        claim_id = f"claim_contract_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        pg_writes.create_claim(
            {
                "claim_id": claim_id, "workspace_id": "ws_contract", "title": "t",
                "claim_text": "c", "claim_type": "empirical", "status": "draft",
                "scope": "working", "confidence": 0.0, "qualifiers_json": "{}",
                "corpus_json": "[]", "warrant": "", "backing": "", "rebuttal": "",
                "strongest_counter": "", "writing_brief": "", "decision": "",
                "created_at": now, "updated_at": now,
            },
            {
                "event_id": f"evt_{uuid.uuid4().hex[:12]}", "claim_id": claim_id,
                "action": "create", "actor": actor, "note": "", "created_at": now,
            },
        )
        return claim_id

    def _audit(self, claim_id: str, actor: str) -> list[dict]:
        with core_connection() as conn:
            rows = conn.execute(
                "SELECT action,result,actor_id FROM public.audit_events "
                "WHERE aggregate_id=%s AND actor_id=%s ORDER BY created_at",
                (claim_id, actor),
            ).fetchall()
        return [dict(row) for row in rows]

    def test_claim_success_and_denied_are_audited_with_actor(self) -> None:
        actor = f"auditor-{uuid.uuid4().hex[:8]}"
        claim_id = self._claim(actor)
        now = datetime.now(timezone.utc).isoformat()
        pg_writes.update_claim(
            claim_id, {"status": "accepted", "updated_at": now},
            {"event_id": f"evt_{uuid.uuid4().hex[:12]}", "claim_id": claim_id,
             "action": "decision:accept", "actor": actor, "note": "", "created_at": now},
        )
        pg_writes.audit_denied(
            claim_id, action="decision:accept", actor=actor,
            reason="formal gate failed", code="FORMAL_GATE_FAILED",
        )
        rows = self._audit(claim_id, actor)
        self.assertTrue(any(row["result"] == "succeeded" for row in rows))
        self.assertTrue(any(row["result"] == "denied" for row in rows))

    def test_arbitration_success_audits_actor(self) -> None:
        actor = f"auditor-{uuid.uuid4().hex[:8]}"
        claim_id = self._claim(actor)
        case = ArbitrationService().ensure_claim_case(claim_id, (), actor=actor)
        with core_connection() as conn:
            row = conn.execute(
                "SELECT actor_id,action FROM public.audit_events "
                "WHERE aggregate_type='arbitration_case' AND aggregate_id=%s "
                "AND actor_id=%s LIMIT 1",
                (case.case_id, actor),
            ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["actor_id"], actor)


if __name__ == "__main__":
    unittest.main()
