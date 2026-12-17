"""P1.2 reproducible DSH patch/test/candidate record checks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.check_plugins import main


class DshPluginLoopTest(unittest.TestCase):
    def test_candidate_record_is_reproducible_and_not_promoted(self):
        path = Path(
            "docs/ops/candidates/DSH-2026-12-17-check-plugins-declarations.json"
        )
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "candidate")
        self.assertTrue(data["requires_human_approval"])
        self.assertFalse(data["promoted"])
        self.assertIn("scripts/check_plugins.py", data["patch"]["files"])
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    unittest.main()
