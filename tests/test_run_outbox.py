"""B3 run outbox reader tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.runtime import run_outbox


class _Cursor:
    def __init__(self, rows=None, rowcount=0):
        self._rows = rows or []
        self.rowcount = rowcount

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _Conn:
    def __init__(self, rows=None, rowcount=0):
        self.rows = rows or []
        self.rowcount = rowcount

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args, **kwargs):
        return _Cursor(self.rows, self.rowcount)

    def commit(self):
        return None


class RunOutboxTest(unittest.TestCase):
    def test_pending_events_parse_payload(self):
        conn = _Conn(rows=[{
            "id": 1, "run_id": "run_1", "kind": "completed",
            "payload_json": {"status": "completed"}, "idempotency_key": "k1", "created_at": None,
        }])
        with mock.patch.object(run_outbox, "core_connection", return_value=conn):
            events = run_outbox.pending_events()
        self.assertEqual(events[0].run_id, "run_1")
        self.assertEqual(events[0].payload["status"], "completed")

    def test_mark_published_counts_rows(self):
        with mock.patch.object(run_outbox, "core_connection", return_value=_Conn(rowcount=2)):
            self.assertEqual(run_outbox.mark_published([1, 2]), 2)
        self.assertEqual(run_outbox.mark_published([]), 0)


if __name__ == "__main__":
    unittest.main()
