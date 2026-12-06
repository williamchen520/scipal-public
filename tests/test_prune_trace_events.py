"""Trace partition retention tests."""

from __future__ import annotations

import datetime as dt
import unittest

from scripts.prune_trace_events import cutoff_month, expired_partitions


class TraceRetentionTests(unittest.TestCase):
    def test_cutoff_month(self) -> None:
        self.assertEqual(cutoff_month(90, dt.date(2027, 2, 1)), (2026, 11))

    def test_expired_partitions(self) -> None:
        names = ["trace_events_2026_10", "trace_events_2026_11", "trace_events_2026_12", "trace_events_default"]
        self.assertEqual(
            expired_partitions(names, 30, dt.date(2026, 12, 6)),
            ["trace_events_2026_10"],
        )

    def test_default_partition_never_dropped(self) -> None:
        self.assertEqual(expired_partitions(["trace_events_default"], 1), [])


if __name__ == "__main__":
    unittest.main()
