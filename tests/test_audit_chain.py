"""LOG-09: audit_events HMAC chain verification."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from services.audit.chain import verify_workspace
from services.governance.audit import AuditEvent, GENESIS, _audit_key, event_hash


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
    def test_audit_hmac_key_modes(self):
        for env in ({"APP_MODE": "PROD_MODE"}, {"SCIPAL_ENV": "production"}):
            with self.subTest(env=env):
                with mock.patch.dict(
                    os.environ,
                    {**env, "SCIPAL_AUDIT_HMAC_KEY": ""},
                    clear=True,
                ):
                    with self.assertRaises(RuntimeError):
                        _audit_key()
        with mock.patch.dict(
            os.environ,
            {"APP_MODE": "DEV_MODE", "SCIPAL_ENV": "", "SCIPAL_AUDIT_HMAC_KEY": ""},
            clear=True,
        ):
            self.assertEqual(len(_audit_key()), 32)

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

    def test_verify_allows_legacy_empty_prefix_only(self):
        legacy = _row(
            _event("legacy", "2026-12-08T00:00:00+00:00"), "", "",
        )
        first = _event("e1", "2026-12-08T00:00:01+00:00")
        first_hash = event_hash(first, GENESIS)
        rows = [
            legacy,
            _row(first, GENESIS, first_hash),
        ]
        result = verify_workspace(FakeConn(rows), "ws_a")
        self.assertTrue(result["ok"])
        self.assertEqual(result["skipped_legacy"], 1)
        self.assertEqual(result["checked"], 1)

    def test_verify_rejects_empty_hash_after_chain_start(self):
        first = _event("e1", "2026-12-08T00:00:00+00:00")
        first_hash = event_hash(first, GENESIS)
        late_empty = _row(
            _event("late-empty", "2026-12-08T00:00:01+00:00"), "", "",
        )
        result = verify_workspace(
            FakeConn([_row(first, GENESIS, first_hash), late_empty]),
            "ws_a",
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "empty_hash_after_chain_start")
        self.assertEqual(result["broken_at"], 1)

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
