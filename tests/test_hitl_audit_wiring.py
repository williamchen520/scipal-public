"""P1.1: HITL decisions append audit events in the same transaction."""

from __future__ import annotations

import unittest
from unittest import mock

from services.scheduler import hitl


class _Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value


class _Conn:
    def __init__(self):
        self.calls = []
        self.committed = 0

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if sql.startswith("SELECT task_id"):
            return _Result({
                "task_id": "task_1", "status": "waiting_human",
                "created_by": "owner", "run_id": "run_1",
            })
        if sql.startswith("UPDATE agent_tasks"):
            return _Result({"task_id": "task_1", "status": "queued"})
        return _Result(None)

    def commit(self):
        self.committed += 1

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class HitlAuditWiringTest(unittest.TestCase):
    def test_self_approval_decision_appends_marked_audit_event(self):
        conn = _Conn()
        events = []
        with mock.patch.object(hitl, "core_connection", return_value=conn), \
             mock.patch.object(hitl, "append_audit", side_effect=lambda _pg, event: events.append(event)):
            result = hitl.decide(
                "task_1", "approve", actor="owner",
                reason="local research approval", personal_self_approval=True,
            )
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event.task_id, "task_1")
        self.assertEqual(event.run_id, "run_1")
        self.assertEqual(event.correlation_id, "run_1")
        self.assertTrue(event.metadata["personal_self_approval"])
        self.assertEqual(event.action, "agent_task.approve")
        self.assertIn("decision_id", result["decision"])
        self.assertEqual(conn.committed, 1)

    def test_non_self_decision_appends_human_audit_event(self):
        conn = _Conn()
        events = []
        with mock.patch.object(hitl, "core_connection", return_value=conn), \
             mock.patch.object(hitl, "append_audit", side_effect=lambda _pg, event: events.append(event)):
            hitl.decide("task_1", "reject", actor="owner", reason="not enough evidence")
        self.assertEqual(events[0].action, "agent_task.reject")
        self.assertEqual(events[0].result, "rejected")
        self.assertFalse(events[0].metadata["personal_self_approval"])

    def test_agent_actor_is_rejected_before_db(self):
        with self.assertRaises(ValueError):
            hitl.decide("task_1", "approve", actor="agent", personal_self_approval=True)


if __name__ == "__main__":
    unittest.main()
