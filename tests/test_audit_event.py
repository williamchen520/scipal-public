import unittest
from dataclasses import replace
from pathlib import Path

from services.governance.audit import AuditEvent, GENESIS, append_audit, event_hash, new_event


class AuditEventTest(unittest.TestCase):
    def test_workspace_is_required(self):
        with self.assertRaises(TypeError):
            new_event(
                aggregate_type="proposal", aggregate_id="p1", action="approve",
                result="succeeded", actor_id="human",
            )

    def test_new_event_has_defaults(self):
        event = new_event(
            workspace_id="ws_default",
            aggregate_type="proposal", aggregate_id="p1", action="approve",
            result="succeeded", actor_id="human",
        )
        self.assertEqual(event.workspace_id, "ws_default")
        self.assertTrue(event.event_id)
        self.assertEqual(event.before, {})

    def test_event_is_frozen(self):
        event = new_event(
            workspace_id="ws_default",
            aggregate_type="artifact", aggregate_id="a1", action="created",
            result="succeeded", actor_id="human",
        )
        with self.assertRaises(Exception):
            event.result = "failed"  # type: ignore[misc]

    def test_empty_batch_and_task_bind_null(self):
        class FakeCursor:
            def fetchone(self):
                return None

        class FakeConn:
            def __init__(self):
                self.params = None
                self.sql = []

            def execute(self, sql, params):
                self.sql.append(sql)
                self.params = params
                return FakeCursor()

        conn = FakeConn()
        append_audit(conn, new_event(
            workspace_id="ws_default",
            aggregate_type="system", aggregate_id="x", action="smoke",
            result="succeeded", actor_id="system",
        ))
        self.assertIsNone(conn.params[11])
        self.assertIsNone(conn.params[12])
        self.assertTrue(conn.params[15])
        self.assertTrue(conn.params[16])
        self.assertEqual(conn.params[20], 2)
        joined = "\n".join(conn.sql)
        self.assertIn("pg_advisory_xact_lock", joined)
        self.assertIn("ORDER BY chain_seq DESC", joined)

    def test_proposal_and_artifact_paths_emit_audit(self):
        proposal = Path("services/proposals/review.py").read_text(encoding="utf-8")
        artifact = Path("services/artifacts/manifest.py").read_text(encoding="utf-8")
        self.assertIn("append_audit", proposal)
        self.assertIn("append_audit", artifact)

    def test_correlation_fields(self):
        event = new_event(
            workspace_id="ws_default", aggregate_type="task", aggregate_id="t1",
            action="completed", result="succeeded", actor_id="worker",
            task_id="t1", run_id="r1", plugin_id="scanpy",
            correlation_id="corr_1",
        )
        self.assertEqual(event.run_id, "r1")
        self.assertEqual(event.plugin_id, "scanpy")
        self.assertEqual(event.correlation_id, "corr_1")
        plain = new_event(
            workspace_id="ws_default", aggregate_type="task", aggregate_id="t1",
            action="completed", result="succeeded", actor_id="worker",
        )
        self.assertNotEqual(event_hash(event, GENESIS), event_hash(plain, GENESIS))

    def test_correlation_defaults_to_task(self):
        event = new_event(
            workspace_id="ws_default", aggregate_type="task", aggregate_id="t1",
            action="completed", result="succeeded", actor_id="worker", task_id="t1",
        )
        self.assertEqual(event.correlation_id, "t1")

    def test_v2_event_hash_includes_object_digest(self):
        first = new_event(
            workspace_id="ws_default", aggregate_type="code_derivation",
            aggregate_id="d1", action="code.derivation.frozen",
            result="succeeded", actor_id="human", object_digest="sha256:a",
            event_version=2,
        )
        second = new_event(
            workspace_id="ws_default", aggregate_type="code_derivation",
            aggregate_id="d1", action="code.derivation.frozen",
            result="succeeded", actor_id="human", object_digest="sha256:b",
            event_version=2,
        )
        self.assertNotEqual(event_hash(first, GENESIS), event_hash(second, GENESIS))

    def test_v1_event_hash_is_unchanged_by_v2_fields(self):
        first = AuditEvent(
            event_id="e1", workspace_id="ws_default",
            aggregate_type="claim", aggregate_id="c1",
            action="accept", result="succeeded", actor_id="human",
            created_at="2026-12-19T00:00:00+00:00",
        )
        second = AuditEvent(
            event_id="e1", workspace_id="ws_default",
            aggregate_type="claim", aggregate_id="c1",
            action="accept", result="succeeded", actor_id="human",
            created_at="2026-12-19T00:00:00+00:00",
            object_digest="sha256:a",
        )
        self.assertEqual(event_hash(first, GENESIS), event_hash(second, GENESIS))

    def test_event_hash_is_stable_across_mapping_order(self):
        first = new_event(
            workspace_id="ws_default", aggregate_type="task",
            aggregate_id="t1", action="completed", result="succeeded",
            actor_id="worker", before={"a": 1, "b": 2},
            metadata={"nested": {"x": 1, "y": 2}},
        )
        second = replace(
            first, before={"b": 2, "a": 1},
            metadata={"nested": {"y": 2, "x": 1}},
        )
        self.assertEqual(event_hash(first, GENESIS), event_hash(second, GENESIS))


if __name__ == "__main__":
    unittest.main()
