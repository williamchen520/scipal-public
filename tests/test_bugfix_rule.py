"""Bugfix evidence rule and template tests."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class BugfixRuleTests(unittest.TestCase):
    def test_rules_require_evidence(self) -> None:
        rules = (ROOT / ".dsh_rules").read_text(encoding="utf-8")
        self.assertIn("2.3.1 bugfix 证据", rules)
        self.assertIn("fail-first", rules)
        self.assertIn("impact 报告", rules)

    def test_template_has_bugfix_section(self) -> None:
        template = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8")
        self.assertIn("Bugfix 证据", template)
        self.assertIn("fail-first", template)
        self.assertIn("impact-reviewed", template)


if __name__ == "__main__":
    unittest.main()
