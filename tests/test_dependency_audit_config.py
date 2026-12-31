"""Dependency audit configuration tests."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class DependencyAuditConfigTests(unittest.TestCase):
    def test_weekly_workflow(self) -> None:
        workflow = (ROOT / ".github/workflows/dependency-audit.yml").read_text(encoding="utf-8")
        self.assertIn("schedule:", workflow)
        self.assertIn("cron:", workflow)
        self.assertIn("pip-audit -r requirements.txt", workflow)
        self.assertIn("pip-audit -r requirements.lock", workflow)
        self.assertIn("dependency-audit-report", workflow)

    def test_doc_exists(self) -> None:
        self.assertTrue((ROOT / "docs/security/dependency-audit.md").exists())


if __name__ == "__main__":
    unittest.main()
