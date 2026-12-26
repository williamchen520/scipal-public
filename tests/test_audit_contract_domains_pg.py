"""LOG-10: proposal and artifact audit contracts (PG)."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated
import uuid
from datetime import datetime, timezone

from services.artifacts.manifest import append_event, content_hash, create_manifest
from services.claims import pg_writes
from services.db.pg_pool import core_connection
from services.proposals.drafts import create_draft, submit_draft
from services.proposals.review import review_batch


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class AuditContractDomainsPGTests(unittest.TestCase):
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

    def _audit(self, aggregate_id: str, actor: str) -> list[dict]:
        with core_connection() as conn:
            rows = conn.execute(
                "SELECT action,result,actor_id FROM public.audit_events "
                "WHERE aggregate_id=%s AND actor_id=%s ORDER BY created_at",
                (aggregate_id, actor),
            ).fetchall()
        return [dict(row) for row in rows]

    def test_proposal_success_and_blocked_are_audited_with_actor(self) -> None:
        actor = f"auditor-{uuid.uuid4().hex[:8]}"
        claim_id = self._claim(actor)
        tree = {
            "source_kind": "literature", "document_id": f"doc_{uuid.uuid4().hex[:8]}",
            "section_path": ["Results"], "anchor": {"kind": "literature", "char_start": 0, "char_end": 10},
            "source_marker": {"parser": "test"},
        }
        with core_connection() as conn:
            draft = create_draft(
                claim_id=claim_id, title="contract", claim_text="t", claim_type="other",
                evidence_root_id=f"root_{uuid.uuid4().hex[:8]}", evidence_tree=tree,
                actor=actor, workspace_id="ws_contract", conn=conn,
            )
            proposal = submit_draft(draft["draft_id"], actor=actor, conn=conn)["proposal"]
            conn.commit()
        proposal_id = str(proposal["proposal_id"])
        batch_id = str(uuid.uuid4())
        review_batch(
            batch_op_id=batch_id, action="approve",
            items=[{"proposal_id": proposal_id}], actor=actor, workspace_id="ws_contract",
        )
        review_batch(
            batch_op_id=str(uuid.uuid4()), action="approve",
            items=[{"proposal_id": proposal_id}], actor=actor, workspace_id="ws_contract",
        )
        rows = self._audit(proposal_id, actor)
        self.assertTrue(any(row["result"] == "succeeded" for row in rows))
        self.assertTrue(any(row["result"] == "blocked" for row in rows))

    def test_artifact_event_audits_actor(self) -> None:
        actor = f"auditor-{uuid.uuid4().hex[:8]}"
        manifest = create_manifest(
            artifact_class="other", content_hash=content_hash(f"c-{uuid.uuid4()}"),
            storage_mode="classified", state="draft", scope="working",
            workspace_id="ws_contract", owner_id=actor,
        )
        append_event(manifest["artifact_id"], "created", actor, "contract")
        rows = self._audit(manifest["artifact_id"], actor)
        self.assertTrue(any(row["action"] == "created" and row["result"] == "succeeded" for row in rows))


if __name__ == "__main__":
    unittest.main()
