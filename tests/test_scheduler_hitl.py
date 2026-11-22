"""S9 Phase 4 HITL helpers."""

from __future__ import annotations

import unittest

from services.scheduler.hitl import next_status


class HitlTests(unittest.TestCase):
    def test_next_status(self) -> None:
        self.assertEqual(next_status("approve"), "queued")
        self.assertEqual(next_status("rerun"), "queued")
        self.assertEqual(next_status("reject"), "failed")
        self.assertEqual(next_status("dispute"), "waiting_human")

    def test_rejects_unknown(self) -> None:
        with self.assertRaises(ValueError):
            next_status("maybe")


if __name__ == "__main__":
    unittest.main()
