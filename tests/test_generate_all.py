"""P5: one generate command owns all generated artifacts."""

import unittest
from pathlib import Path

from scripts.generate_all import STEPS


class GenerateAllTest(unittest.TestCase):
    def test_step_order(self) -> None:
        labels = [label for label, _ in STEPS]
        self.assertEqual(labels, ["codemap", "code-map", "code-graph", "spec", "checklist"])

    def test_pre_commit_uses_generate_all(self) -> None:
        text = Path(".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("scripts/generate_all.py --check", text)


if __name__ == "__main__":
    unittest.main()
