"""B7 trace store mapping tests."""

from __future__ import annotations

import unittest

from services.observability.trace_store import row


class TraceStoreTests(unittest.TestCase):
    def test_row_mapping(self) -> None:
        item = row({
            "ts": "2026-11-23T12:00:00+00:00",
            "kind": "route",
            "trace_id": "tr1",
            "span_id": "sp1",
            "route": "/api/tasks",
            "status": 503,
            "duration_ms": 1.5,
            "task_id": "task1",
        })
        self.assertEqual(item["kind"], "http")
        self.assertEqual(item["name"], "/api/tasks")
        self.assertEqual(item["status"], "error")
        self.assertEqual(item["duration_ms"], 1)
        self.assertEqual(item["task_id"], "task1")


if __name__ == "__main__":
    unittest.main()
