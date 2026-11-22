"""S6 human action ledger tests."""

from __future__ import annotations

import unittest

from services.audit.human_actions import normalize_action


class HumanActionTests(unittest.TestCase):
    def test_normalize(self) -> None:
        row = normalize_action(actor="u1", action="adjudicate:accept", target="p1", at="2026-01-01", source="adjudication")
        self.assertEqual(row["actor"], "u1")
        self.assertEqual(row["action"], "adjudicate:accept")
        self.assertEqual(row["detail"], {})


if __name__ == "__main__":
    unittest.main()
