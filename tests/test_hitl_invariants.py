"""Behavioral checks for the 11 HITL invariants (I1-I11)."""

from __future__ import annotations

import ast
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from flask import Flask

from services.arbitration.contracts import (
    ArbitrationCase,
    ArbitrationError,
    ArbitrationPolicy,
    ArbitrationSubject,
)
from services.arbitration.engine import InMemoryArbitrationEngine
from services.claims import service as claims_service
from services.governance.audit import append_audit, new_event


def _card(**overrides):
    card = {
        "claim_id": "c1",
        "claim_text": "claim",
        "scope": "formal",
        "evidence": [
            {
                "paper_id": "p1", "corpus_snapshot_id": "s1",
                "node_type": "sentence", "node_id": "sent1", "relation": "supports",
            },
            {
                "paper_id": "p2", "corpus_snapshot_id": "s1",
                "node_type": "sentence", "node_id": "sent2", "relation": "supports",
            },
        ],
    }
    card.update(overrides)
    return card


class _Cursor:
    def fetchall(self):
        return []


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return _Cursor()


class HitlInvariantTests(unittest.TestCase):
    def _gate(self, card, *, state="none", conflict=False, require_scope=True):
        decision = SimpleNamespace(state=state, conflict=conflict)
        with mock.patch("services.claims.pg_read.get_claim", return_value=card), \
             mock.patch("services.arbitration.service.ArbitrationService.evaluate_claim", return_value=decision), \
             mock.patch("services.db.pg_pool.core_connection", return_value=_Conn()):
            return claims_service.formal_gate("c1", require_scope=require_scope)

    def test_i1_transition_cannot_skip(self):
        engine = InMemoryArbitrationEngine()
        case = ArbitrationCase(
            case_id="case_i1",
            subject=ArbitrationSubject(subject_type="claim", subject_id="c1"),
            policy=ArbitrationPolicy(),
        )
        engine.open(case)
        with self.assertRaises(ArbitrationError):
            engine.transition("case_i1", "accept_main", actor="human")

    def test_i2_arbitration_core_does_not_import_claims(self):
        for name in ("engine.py", "store.py"):
            text = Path("services/arbitration", name).read_text(encoding="utf-8")
            tree = ast.parse(text)
            imported = {
                node.module for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module
            }
            self.assertFalse(any(m.startswith(("services.claims", "services.review", "services.agents")) for m in imported), name)

    def test_i3_agents_do_not_write_arbitration_tables(self):
        for path in Path("agent_plugins").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("INSERT INTO arbitration.", text, str(path))

    def test_i4_working_scope_fails_formal_gate(self):
        result = self._gate(_card(scope="working"))
        self.assertFalse(result["ok"])
        self.assertFalse(result["checks"]["scope_formal"])

    def test_i5_formal_requires_snapshot_and_anchor(self):
        card = _card(evidence=[{"paper_id": "p1", "relation": "supports"}])
        result = self._gate(card)
        self.assertFalse(result["checks"]["evidence_snapshot"])
        self.assertFalse(result["checks"]["anchors"])

    def test_i6_unresolved_conflict_blocks_accept(self):
        result = self._gate(_card(), state="none", conflict=True)
        self.assertFalse(result["ok"])
        self.assertTrue(result["arbitration_required"])

    def test_i7_ingest_failure_is_failed_not_success(self):
        from services.search.ingest import IngestService
        import tempfile

        class Tasks:
            def __init__(self):
                self.data = {}

            def set(self, task_id, **kwargs):
                self.data.setdefault(task_id, {}).update(kwargs)

            def cancelled(self, task_id):
                return False

        with tempfile.TemporaryDirectory() as tmp:
            svc = IngestService(db_path=Path(tmp) / "x.db", xml_dir=Path(tmp))
        svc.tasks = Tasks()
        svc.writer = None
        svc._download_batch = mock.Mock(return_value=[{"pmc_id": "PMC1"}])
        svc._write_batch = mock.Mock(return_value=0)
        svc._embed_batch = mock.Mock(side_effect=RuntimeError("embed down"))
        svc._run("t1", ["PMC1"], 1)
        self.assertEqual(svc.tasks.data["t1"]["status"], "failed")

    def test_i8_human_action_token_required(self):
        from services.security.human_action import require_human_action

        app = Flask(__name__)
        with app.test_request_context("/", method="POST"):
            with mock.patch.dict(os.environ, {"SCIPAL_HUMAN_ACTION_TOKEN": "s"}):
                with self.assertRaises(Exception):
                    require_human_action()

    def test_i9_dsh_does_not_write_adjudication_tables(self):
        for path in Path("mcp_server").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("INSERT INTO claims.", text, str(path))
            self.assertNotIn("INSERT INTO publication.", text, str(path))

    def test_i10_state_transition_writes_audit(self):
        class Cursor:
            def fetchone(self):
                return None

        class Conn:
            def __init__(self):
                self.sql = ""

            def execute(self, sql, params=None):
                self.sql = sql
                return Cursor()

        conn = Conn()
        append_audit(conn, new_event(
            workspace_id="ws_default", aggregate_type="claim", aggregate_id="c1",
            action="accept", result="succeeded", actor_id="human",
        ))
        self.assertIn("audit_events", conn.sql)

    def test_i11_harness_does_not_write_claims_or_arbitration(self):
        for path in Path("mcp_server").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("INSERT INTO arbitration.", text, str(path))


if __name__ == "__main__":
    unittest.main()
