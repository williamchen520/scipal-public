"""Secret scan configuration tests."""

from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SecretScanConfigTests(unittest.TestCase):
    def test_config_extends_default(self) -> None:
        data = tomllib.loads((ROOT / ".gitleaks.toml").read_text(encoding="utf-8"))
        self.assertTrue(data["extend"]["useDefault"])
        self.assertTrue(data["allowlists"])

    def test_workflow_and_hook_reference_config(self) -> None:
        workflow = (ROOT / ".github/workflows/secret-scan.yml").read_text(encoding="utf-8")
        hook = (ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("gitleaks detect", workflow)
        self.assertIn(".gitleaks.toml", workflow)
        self.assertIn("gitleaks protect", hook)


if __name__ == "__main__":
    unittest.main()
