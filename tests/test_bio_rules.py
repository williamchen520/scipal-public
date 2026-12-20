"""C6 BioCodeRules tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.bio_rules import evaluate_bio_rules
from code_rag.code_intelligence import CodeIntelligence
from code_rag.package_profile import build_package_profile
from code_rag.refactor_plan import build_refactor_plan


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class BioRulesTest(unittest.TestCase):
    def _complete(self, root: Path) -> None:
        _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        _write(root, "LICENSE", "MIT License\nPermission is hereby granted, free of charge\n")
        _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        _write(root, "src/bio_demo/core.py", "def run():\n    return 1\n")
        _write(root, "tests/test_core.py", "def test_run():\n    assert True\n")

    def test_complete_profile_passes_required_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._complete(root)
            result = evaluate_bio_rules(build_package_profile(root))
            self.assertEqual(result["status"], "passed")
            self.assertTrue(all(
                item["status"] != "FAIL" for item in result["rules"]
            ))
            by_id = {item["id"]: item for item in result["rules"]}
            self.assertEqual(by_id["data_contract.declared"]["status"], "N/A")
            self.assertEqual(by_id["security.scan"]["status"], "N/A")

    def test_missing_license_and_tests_block_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pyproject.toml", "[project]\nname = 'demo'\nversion = '1.0.0'\n")
            result = evaluate_bio_rules(build_package_profile(root))
            self.assertEqual(result["status"], "failed")
            self.assertIn("license.declared", result["blocking"])
            self.assertIn("tests.present", result["blocking"])

    def test_security_findings_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._complete(root)
            result = evaluate_bio_rules(
                build_package_profile(root), security_findings=[{"rule": "secret"}],
            )
            security = next(item for item in result["rules"] if item["id"] == "security.scan")
            self.assertEqual(security["status"], "FAIL")
            self.assertFalse(security["required"])

    def test_refactor_plan_includes_rule_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._complete(root)
            tools = CodeIntelligence(root, snapshot_id="snap_rules", commit="abc")
            plan = build_refactor_plan(
                tools, "split", source="src/bio_demo/core.py",
                parts={"src/bio_demo/run.py": ["run"]},
            )
            self.assertEqual(plan["rule_gate"]["status"], "passed")
            self.assertTrue(plan["rules"])


if __name__ == "__main__":
    unittest.main()
