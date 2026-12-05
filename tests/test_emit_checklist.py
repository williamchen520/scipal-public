"""S-03 generated checklist tests."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.emit_checklist import render

ROOT = Path(__file__).resolve().parent.parent


class ChecklistRenderTests(unittest.TestCase):
    def test_contains_rule_sources(self) -> None:
        text = render(ROOT)
        self.assertIn("Top-level rules", text)
        self.assertIn("0. 四条红线", text)
        self.assertIn("2. 人机协作", text)
        self.assertIn("Executable contract rules", text)
        self.assertIn("architecture.route_unique", text)

    def test_hash_is_stable(self) -> None:
        self.assertEqual(render(ROOT), render(ROOT))


if __name__ == "__main__":
    unittest.main()
