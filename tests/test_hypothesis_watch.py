"""S9 hypothesis watch scheduling tests."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from scripts.schedule_hypothesis_collect import idempotency_key, latest_active_queries


class HypothesisWatchTests(unittest.TestCase):
    def test_idempotency_is_stable_in_bucket(self) -> None:
        with patch("scripts.schedule_hypothesis_collect.datetime") as dt:
            from datetime import datetime as real_datetime, timezone
            dt.now.return_value = real_datetime(2026, 11, 24, 7, 0, tzinfo=timezone.utc)
            first = idempotency_key("q1", 3600)
            second = idempotency_key("q1", 3600)
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("hypothesis_collect:q1:"))

    def test_latest_query_shape(self) -> None:
        with patch("scripts.schedule_hypothesis_collect.core_connection"):
            self.assertEqual(latest_active_queries(0), [])


if __name__ == "__main__":
    unittest.main()
