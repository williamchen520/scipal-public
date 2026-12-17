"""P2.4 Personal baseline release checks."""

from __future__ import annotations

import unittest
from pathlib import Path


class PersonalBaselineTest(unittest.TestCase):
    def test_release_note_names_tag_and_scope(self):
        text = Path("docs/releases/Personal-Baseline-2026-12-18.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("personal-baseline-2026-12-18", text)
        self.assertIn("7fcb834edd0369c2c88b46eb7312850c62873b8d", text)
        self.assertIn("P2.3 Personal Runbook", text)
        self.assertIn("PostgreSQL", text)

    def test_plan_marks_baseline_done(self):
        text = Path("docs/plans/2026-12-17-personal-edition-baseline-plan.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("P2.4", text)
        self.assertIn("personal-baseline-2026-12-18", text)


if __name__ == "__main__":
    unittest.main()
