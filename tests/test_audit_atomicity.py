"""LOG-07: an audit write failure must roll back the domain transaction."""

from __future__ import annotations

import unittest
from unittest import mock

from services.arbitration.store import PostgresArbitrationStore
from services.claims import pg_writes


class FakeCursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class FakeConn:
    def __init__(self, rows):
        self.rows = list(rows)
        self.calls = []
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.committed = exc_type is None
        self.rolled_back = exc_type is not None
        return False

    def execute(self, sql, params=None):
        self.calls.append(sql)
        if sql.strip().upper().startswith("SET "):
            return FakeCursor(None)
        row = self.rows.pop(0) if self.rows else None
        return FakeCursor(row)


class AuditAtomicityTests(unittest.TestCase):
    def test_claim_update_rolls_back_when_audit_fails(self):
        fake = FakeConn([
            {"workspace_id": "ws_a", "status": "draft"},
            {"claim_id": "claim_1"},
            {},
        ])
        event = {"event_id": "e1", "claim_id": "claim_1", "action": "decision:accept",
                 "actor": "human", "note": "", "created_at": "2026-12-08T00:00:00Z"}
        with mock.patch.object(pg_writes, "_pg", return_value=fake):
            with mock.patch.object(pg_writes, "append_audit", side_effect=RuntimeError("audit down")):
                with self.assertRaises(pg_writes.ClaimWriteError):
                    pg_writes.update_claim("claim_1", {"status": "accepted"}, event)
        self.assertTrue(fake.rolled_back)
        self.assertFalse(fake.committed)

    def test_arbitration_event_rolls_back_when_audit_fails(self):
        fake = FakeConn([{"workspace_id": "ws_a"}, {"event_id": "e1"}])
        store = PostgresArbitrationStore()
        with mock.patch("services.arbitration.store.core_connection", return_value=fake):
            with mock.patch("services.arbitration.store.append_audit", side_effect=RuntimeError("audit down")):
                with self.assertRaises(RuntimeError):
                    store.append_event("case_1", "opened", actor="human")
        self.assertTrue(fake.rolled_back)
        self.assertFalse(fake.committed)


if __name__ == "__main__":
    unittest.main()
