import unittest
from pathlib import Path

from services.governance.audit import AuditEvent, append_audit, new_event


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

            def execute(self, sql, params):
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

    def test_proposal_and_artifact_paths_emit_audit(self):
        proposal = Path("services/proposals/review.py").read_text(encoding="utf-8")
        artifact = Path("services/artifacts/manifest.py").read_text(encoding="utf-8")
        self.assertIn("append_audit", proposal)
        self.assertIn("append_audit", artifact)


if __name__ == "__main__":
    unittest.main()
