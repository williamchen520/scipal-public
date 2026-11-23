"""B7 trace query tests."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from services.observability.trace_query import summarize


class TraceQueryTests(unittest.TestCase):
    def test_summary(self) -> None:
        rows = [
            {"status": "ok", "service": "scipal", "started_at": datetime(2026, 11, 23, tzinfo=timezone.utc), "duration_ms": 2},
            {"status": "error", "service": "scipal", "started_at": datetime(2026, 11, 23, tzinfo=timezone.utc), "duration_ms": 3},
        ]
        result = summarize(rows, "task_id", "t1")
        self.assertEqual(result["events"], 2)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(result["duration_ms"], 5)


if __name__ == "__main__":
    unittest.main()
