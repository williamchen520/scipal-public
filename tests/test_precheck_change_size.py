"""PRE-002 v2 classification report and legacy retirement tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from scripts.precheck_change_size import build_v2_report, test_integrity, v2_exit_code

ROOT = Path(__file__).resolve().parent.parent


class PrecheckV2ReportTests(unittest.TestCase):
    def _report(self, paths, added, *, approved="", integrity=None):
        with mock.patch(
            "scripts.precheck_change_size.changed_paths", return_value=paths
        ), mock.patch(
            "scripts.precheck_change_size.file_added",
            side_effect=lambda rel, base, head=None: added[rel],
        ), mock.patch(
            "scripts.precheck_change_size.stock_test_contract", return_value=[]
        ), mock.patch(
            "scripts.precheck_change_size.test_integrity",
            return_value=integrity or [],
        ), mock.patch.dict(
            os.environ, {"SCIPAL_BULK_CHANGE_APPROVED": approved}, clear=False
        ):
            return build_v2_report("origin/dev")

    def test_large_multi_module_change_is_size_report_not_risk_block(self) -> None:
        paths = [
            *[f"services/mod_{index}/code.py" for index in range(10)],
            *[f"tests/test_{index}.py" for index in range(4)],
        ]
        added = {path: 50 for path in paths}
        report = self._report(paths, added)
        self.assertEqual(report["size"]["total_effective"], 700)
        self.assertEqual(report["size"]["source_effective"], 500)
        self.assertEqual(report["size"]["test_effective"], 200)
        self.assertEqual(report["size"]["changed_files"], 14)
        self.assertEqual(report["size"]["test_files_changed"], paths[10:])
        self.assertIn("services/mod_0", report["size"]["changed_modules"])
        self.assertIn("tests", report["size"]["changed_modules"])
        self.assertEqual(report["size_level"], "SIZE_WARN")
        self.assertEqual(report["risk_level"], "NONE")
        self.assertEqual(report["risk"]["classes"], [])
        self.assertFalse(report["risk"]["approval_required"])
        self.assertEqual(report["decision"], "WARN")
        self.assertTrue(report["report_only"])
        self.assertEqual(report["legacy_v1"]["level"], "BLOCK")

    def test_high_risk_change_requires_approval(self) -> None:
        report = self._report(
            ["services/security/authz.py"],
            {"services/security/authz.py": 50},
        )
        self.assertEqual(report["size_level"], "NORMAL")
        self.assertEqual(report["risk_level"], "REVIEW_REQUIRED")
        self.assertEqual(report["risk"]["classes"], ["AUTH_SECURITY"])
        self.assertTrue(report["risk"]["approval_required"])
        self.assertEqual(report["risk"]["approval_source"], "")
        self.assertEqual(report["decision"], "BLOCK")
        self.assertEqual(report["legacy_v1"]["level"], "NORMAL")

    def test_high_risk_change_ignores_env_self_approval(self) -> None:
        report = self._report(
            ["services/security/authz.py"],
            {"services/security/authz.py": 50},
            approved="1",
        )
        self.assertEqual(report["risk"]["approval_source"], "")
        self.assertEqual(report["decision"], "BLOCK")
        self.assertTrue(report["risk"]["approval_required"])

    def test_large_size_never_becomes_block_by_itself(self) -> None:
        paths = [f"services/mod_{index}/code.py" for index in range(20)]
        report = self._report(paths, {path: 50 for path in paths})
        self.assertEqual(report["size"]["total_effective"], 1000)
        self.assertEqual(report["size_level"], "SIZE_LARGE")
        self.assertEqual(report["risk_level"], "NONE")
        self.assertFalse(report["risk"]["approval_required"])
        self.assertEqual(report["decision"], "WARN")
        self.assertEqual(report["legacy_v1"]["level"], "BLOCK")

    def test_fixture_and_vendor_snapshots_are_separate_from_review_size(self) -> None:
        paths = [
            "services/review/code.py",
            "tests/fixtures/code_materialization/snapshots/scanpy/src/scanpy/a.py",
            "vendor/third_party/lib/tool.py",
        ]
        added = {
            paths[0]: 50,
            paths[1]: 1000,
            paths[2]: 300,
        }
        report = self._report(paths, added)
        size = report["size"]
        self.assertEqual(size["total_effective"], 50)
        self.assertEqual(size["source_effective"], 50)
        self.assertEqual(size["test_effective"], 0)
        self.assertEqual(size["raw_effective"], 1350)
        self.assertEqual(size["fixture_effective"], 1300)
        self.assertEqual(size["fixture_source_effective"], 300)
        self.assertEqual(size["fixture_test_effective"], 1000)
        self.assertEqual(
            size["fixture_files_changed"], sorted([paths[1], paths[2]])
        )
        self.assertEqual(report["size_level"], "NORMAL")
        self.assertEqual(report["legacy_v1"]["level"], "BLOCK")
        self.assertEqual(report["risk"]["approval_required"], False)
        self.assertEqual(report["decision"], "PASS")

    def test_v2_report_is_repeatable(self) -> None:
        paths = ["services/security/authz.py", "tests/test_authz.py"]
        added = {path: 20 for path in paths}
        first = self._report(paths, added)
        second = self._report(paths, added)
        self.assertEqual(first, second)

    def test_v2_replay_forwards_historical_head(self) -> None:
        paths = ["services/security/authz.py"]
        added = {paths[0]: 20}
        with mock.patch(
            "scripts.precheck_change_size.changed_paths", return_value=paths
        ) as changed, mock.patch(
            "scripts.precheck_change_size.file_added",
            side_effect=lambda rel, base, head=None: added[rel],
        ) as added_file, mock.patch(
            "scripts.precheck_change_size.stock_test_contract", return_value=[]
        ), mock.patch(
            "scripts.precheck_change_size.test_integrity", return_value=[]
        ), mock.patch.dict(
            os.environ, {"SCIPAL_BULK_CHANGE_APPROVED": ""}, clear=False
        ):
            build_v2_report("origin/dev", head="abc123")
        changed.assert_called_once_with("origin/dev", strict=True, head="abc123")
        added_file.assert_any_call(paths[0], "origin/dev", "abc123")

    def test_v2_report_blocks_on_test_integrity_finding(self) -> None:
        finding = {
            "kind": "skip_added",
            "path": "tests/test_authz.py",
            "text": "@pytest.mark.skip",
        }
        report = self._report(
            ["tests/test_authz.py"],
            {"tests/test_authz.py": 5},
            integrity=[finding],
        )
        self.assertEqual(report["risk"]["test_integrity"], [finding])
        self.assertTrue(report["risk"]["approval_required"])
        self.assertEqual(report["risk_level"], "REVIEW_REQUIRED")
        self.assertEqual(report["decision"], "BLOCK")

    def test_v2_enforce_blocks_unapproved_high_risk(self) -> None:
        report = self._report(
            ["services/security/authz.py"],
            {"services/security/authz.py": 50},
        )
        self.assertEqual(report["decision"], "BLOCK")
        self.assertEqual(v2_exit_code(report, False), 0)
        self.assertEqual(v2_exit_code(report, True), 1)

    def test_v2_enforce_does_not_block_size_only(self) -> None:
        paths = [f"services/mod_{index}/code.py" for index in range(20)]
        report = self._report(paths, {path: 50 for path in paths})
        self.assertEqual(report["decision"], "WARN")
        self.assertEqual(v2_exit_code(report, True), 0)


class TestIntegrityTests(unittest.TestCase):
    def _run(self, path, old, new, added_lines=None):
        with mock.patch(
            "scripts.precheck_change_size._git_file",
            side_effect=[old, new],
        ), mock.patch(
            "scripts.precheck_change_size._added_lines",
            return_value=added_lines or [],
        ):
            return test_integrity([path], "origin/dev")

    def test_removed_test_unit_and_assertions(self) -> None:
        old = (
            "def test_a():\n"
            "    assert True\n"
            "\n"
            "def test_b():\n"
            "    assert True\n"
        )
        new = "def test_a():\n    assert True\n"
        findings = self._run("tests/test_a.py", old, new)
        self.assertIn("test_unit_removed", [item["kind"] for item in findings])
        self.assertIn("assertions_removed", [item["kind"] for item in findings])

    def test_added_skip_marker(self) -> None:
        old = "def test_a():\n    assert True\n"
        new = "@pytest.mark.skip\ndef test_a():\n    assert True\n"
        findings = self._run(
            "tests/test_a.py", old, new, ["@pytest.mark.skip"]
        )
        self.assertEqual(
            [(item["kind"], item["path"]) for item in findings],
            [("skip_added", "tests/test_a.py")],
        )

    def test_skip_text_inside_test_code_is_not_a_marker(self) -> None:
        old = "def test_a():\n    assert True\n"
        new = (
            "def test_a():\n"
            "    assert True\n"
            "\n"
            "def test_marker_text():\n"
            "    assert '@pytest.mark.skip' == '@pytest.mark.skip'\n"
        )
        findings = self._run(
            "tests/test_a.py",
            old,
            new,
            ["    assert '@pytest.mark.skip' == '@pytest.mark.skip'"],
        )
        self.assertEqual(findings, [])

    def test_removed_test_file(self) -> None:
        findings = self._run("tests/test_a.py", "def test_a():\n    assert True\n", "")
        self.assertEqual(
            [(item["kind"], item["path"]) for item in findings],
            [("test_file_removed", "tests/test_a.py")],
        )


class LegacyGateRetirementCliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "precheck_change_size.py"),
                *args,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )

    def test_legacy_size_gate_flag_is_rejected(self) -> None:
        result = self._run("--staged", "--legacy-size-gate")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_policy_v1_is_rejected(self) -> None:
        result = self._run("--staged", "--policy", "v1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def test_policy_v2_remains_supported(self) -> None:
        result = self._run("--staged", "--policy", "v2", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["policy_version"], "pre002-v2")
        self.assertIn("legacy_v1", payload)


if __name__ == "__main__":
    unittest.main()
