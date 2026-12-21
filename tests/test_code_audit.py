from __future__ import annotations

import unittest
from unittest import mock

from services.governance.code_audit import (
    record_archify_check,
    record_bio_code_author_completed,
    record_code_analysis,
    record_code_graph_query,
    record_code_review_decision,
    record_code_proposal_created,
    record_code_proposal_gate,
    record_compatibility_gate,
    record_refactor_plan,
)


class _Cursor:
    def fetchone(self):
        return None


class _Conn:
    def __init__(self):
        self.sql = []
        self.params = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        self.params.append(params)
        return _Cursor()

    def commit(self):
        return None


class _Context:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        return False


class CodeAuditTest(unittest.TestCase):
    def _call(self, fn):
        conn = _Conn()
        with mock.patch(
            "services.governance.code_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = fn()
        insert_index = next(
            index for index, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        return event_id, conn.params[insert_index]

    def test_proposal_event(self):
        event_id, params = self._call(lambda: record_code_proposal_created(
            workspace_id="ws_1",
            actor="u1",
            proposal={
                "proposal_id": "prop_1",
                "files": [{"path": "src/a.py", "content": "x = 1\n"}],
                "parameter_digest": "sha256:params",
            },
            task_id="task_1",
        ))
        self.assertTrue(event_id)
        self.assertEqual(params[4], "code.proposal.created")
        self.assertEqual(params[5], "succeeded")
        self.assertEqual(params[20], 2)

    def test_worker_event(self):
        event_id, params = self._call(lambda: record_bio_code_author_completed(
            workspace_id="ws_1",
            actor="worker",
            task_id="task_1",
            proposal={"proposal_id": "prop_1", "parameter_digest": "sha256:params"},
            derivation={"derivation_id": "deriv_1", "status": "candidate"},
        ))
        self.assertTrue(event_id)
        self.assertEqual(params[4], "bio_code_author.completed")
        self.assertEqual(params[20], 2)

    def test_analysis_and_graph_query_events(self):
        _, analysis = self._call(lambda: record_code_analysis(
            workspace_id="ws_1", actor="analyst",
            profile={
                "package_name": "bio-demo", "version": "1.0.0",
                "profile_digest": "sha256:profile", "snapshot_id": "snap_1",
            },
            evidence_refs=["E1", "E2"],
        ))
        self.assertEqual(analysis[4], "code.analysis.completed")
        self.assertEqual(analysis[5], "succeeded")
        self.assertIn("bio-demo@1.0.0", str(analysis[3]))
        _, query = self._call(lambda: record_code_graph_query(
            workspace_id="ws_1", actor="analyst", package="bio-demo",
            version="1.0.0", snapshot_id="snap_1", tool="symbol_search",
            query="run", result_count=2,
        ))
        self.assertEqual(query[4], "code.graph.queried")
        self.assertEqual(query[5], "succeeded")

    def test_refactor_and_compatibility_events(self):
        _, plan = self._call(lambda: record_refactor_plan(
            workspace_id="ws_1", actor="planner",
            plan={
                "operation": "split", "source": "src/core.py",
                "affected_files": ["tests/test_core.py"],
                "tests": ["tests/test_core.py"],
                "rule_gate": {"status": "passed", "blocking": []},
            },
        ))
        self.assertEqual(plan[4], "code.refactor.plan.created")
        self.assertEqual(plan[5], "succeeded")
        _, gate = self._call(lambda: record_compatibility_gate(
            workspace_id="ws_1", actor="gate",
            result={
                "before": {"package_name": "bio-demo", "version": "1.0.0"},
                "after": {"package_name": "bio-demo", "version": "2.0.0"},
                "verdict": "breaking", "promotable": False,
                "reasons": ["public API removed: run"],
                "api_diff": {"breaking": True},
            },
        ))
        self.assertEqual(gate[4], "code.compatibility.evaluated")
        self.assertEqual(gate[5], "failed")
        self.assertEqual(gate[31], "breaking")

    def test_review_decision_event_has_actor_and_reason(self):
        _, decision = self._call(lambda: record_code_review_decision(
            workspace_id="ws_1", actor="reviewer",
            decision={"decision": "approved", "reason": "checked"},
            plan={"operation": "split", "status": "planned"},
            evidence_refs=["plan:1"],
        ))
        self.assertEqual(decision[4], "code.review.decided")
        self.assertEqual(decision[6], "reviewer")
        self.assertEqual(decision[9], "checked")
        self.assertIn('"persisted_to_audit_chain": true', str(decision[13]))

    def test_review_decision_requires_known_decision(self):
        self.assertEqual(record_code_review_decision(
            workspace_id="ws_1", actor="reviewer",
            decision={"decision": "maybe", "reason": "invalid"},
        ), "")

    def test_review_decision_requires_human_actor(self):
        self.assertEqual(record_code_review_decision(
            workspace_id="ws_1", actor="system",
            decision={"decision": "approved", "reason": "automated"},
        ), "")

    def test_archify_check_event(self):
        _, event = self._call(lambda: record_archify_check(
            workspace_id="ws_1", actor="architect",
            result={
                "archify_commit": "fdca69ddb12499a0f1c9264f1857a8410bf3df49",
                "pinned": True, "exit_code": 0, "findings": 1,
                "boundary_findings": 0, "parity_ok": True,
                "summary": {"errors": 0, "warnings": 1},
                "analysis": {"configDigest": "sha256:cfg"},
                "rules": ["architecture/boundary"],
            },
        ))
        self.assertEqual(event[4], "code.architecture.checked")
        self.assertEqual(event[5], "succeeded")
        self.assertEqual(event[31], "passed")
        self.assertIn("configDigest", str(event[13]))

    def test_proposal_gate_event(self):
        _, event = self._call(lambda: record_code_proposal_gate(
            workspace_id="ws_1", actor="gate",
            proposal={
                "proposal_id": "prop_1", "code_digest": "sha256:code",
                "citations": ["E1"], "provider": "local_model",
                "base_snapshot": "snap_1",
            },
            gate={
                "status": "failed", "promotion_ready": False,
                "blocking": ["tests_failed"], "pending": [],
                "bio_rules": {"status": "passed"},
                "compatibility": {"verdict": "breaking"},
                "tests": {"passed": False}, "golden": {"passed": True},
            },
        ))
        self.assertEqual(event[4], "code.proposal_gate.evaluated")
        self.assertEqual(event[5], "failed")
        self.assertEqual(event[31], "failed")
        self.assertIn("tests_failed", str(event[13]))


if __name__ == "__main__":
    unittest.main()
