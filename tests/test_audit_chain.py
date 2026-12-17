"""LOG-09: audit_events HMAC chain verification."""

from __future__ import annotations

import unittest

from services.audit.chain import verify_workspace
from services.governance.audit import AuditEvent, GENESIS, event_hash


def _event(event_id: str, created_at: str) -> AuditEvent:
    return AuditEvent(
        event_id=event_id,
        workspace_id="ws_a",
        aggregate_type="claim",
        aggregate_id="c1",
        action="accept",
        result="succeeded",
        actor_id="human",
        created_at=created_at,
    )


def _row(event: AuditEvent, prev: str, digest: str) -> dict:
    return {
        "event_id": event.event_id,
        "workspace_id": event.workspace_id,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "action": event.action,
        "result": event.result,
        "actor_id": event.actor_id,
        "before_json": event.before,
        "after_json": event.after,
        "reason": event.reason,
        "evidence_root_id": event.evidence_root_id,
        "batch_op_id": event.batch_op_id,
        "task_id": event.task_id,
        "metadata": event.metadata,
        "run_id": event.run_id,
        "plugin_id": event.plugin_id,
        "correlation_id": event.correlation_id,
        "created_at": event.created_at,
        "prev_hash": prev,
        "event_hash": digest,
    }


class FakeCursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class FakeConn:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql, params=None):
        return FakeCursor(self.rows)


class AuditChainTests(unittest.TestCase):
    def test_event_hash_changes_with_prev(self):
        event = _event("e1", "2026-12-08T00:00:00+00:00")
        self.assertNotEqual(event_hash(event, GENESIS), event_hash(event, "a" * 64))

    def test_verify_accepts_valid_chain(self):
        first = _event("e1", "2026-12-08T00:00:00+00:00")
        first_hash = event_hash(first, GENESIS)
        second = _event("e2", "2026-12-08T00:00:01+00:00")
        second_hash = event_hash(second, first_hash)
        rows = [
            _row(first, GENESIS, first_hash),
            _row(second, first_hash, second_hash),
        ]
        result = verify_workspace(FakeConn(rows), "ws_a")
        self.assertTrue(result["ok"])
        self.assertEqual(result["checked"], 2)

    def test_verify_rejects_tampered_row(self):
        event = _event("e1", "2026-12-08T00:00:00+00:00")
        digest = event_hash(event, GENESIS)
        row = _row(event, GENESIS, digest)
        row["actor_id"] = "someone-else"
        result = verify_workspace(FakeConn([row]), "ws_a")
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_at"], 0)


if __name__ == "__main__":
    unittest.main()
