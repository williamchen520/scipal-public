"""S9 Phase 4 HITL helpers."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.scheduler.hitl import next_status, validate_personal_self_approval


class HitlTests(unittest.TestCase):
    def test_next_status(self) -> None:
        self.assertEqual(next_status("approve"), "queued")
        self.assertEqual(next_status("rerun"), "queued")
        self.assertEqual(next_status("reject"), "failed")
        self.assertEqual(next_status("dispute"), "waiting_human")

    def test_rejects_unknown(self) -> None:
        with self.assertRaises(ValueError):
            next_status("maybe")

    def test_personal_self_approval_requires_creator_and_approve(self) -> None:
        self.assertTrue(
            validate_personal_self_approval("approve", "owner", "owner", True)
        )
        self.assertFalse(
            validate_personal_self_approval("approve", "owner", "owner", False)
        )
        with self.assertRaises(ValueError):
            validate_personal_self_approval("reject", "owner", "owner", True)
        with self.assertRaises(ValueError):
            validate_personal_self_approval("approve", "other", "owner", True)
        with self.assertRaises(ValueError):
            validate_personal_self_approval("approve", "", "owner", True)

    def test_self_approval_migration(self) -> None:
        text = Path("deploy/sql/134_personal_self_approval.sql").read_text(encoding="utf-8")
        self.assertIn("personal_self_approval", text)
        self.assertIn("agent_task_decisions", text)


if __name__ == "__main__":
    unittest.main()
