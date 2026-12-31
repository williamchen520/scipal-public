"""SDD change classification tests."""

from __future__ import annotations

import unittest

from scripts.classify_changes import (
    changed_modules,
    classify,
    classify_risk,
    is_test_path,
)


class ClassifyChangesTests(unittest.TestCase):
    def test_plain_docs(self) -> None:
        result = classify(["docs/plans/x.md", "README.md"])
        self.assertTrue(result["docs_only"])
        self.assertFalse(result["tests_required"])

    def test_architecture_docs_not_docs_only(self) -> None:
        result = classify(["docs/architecture/SUBSYSTEM-BOUNDARIES.md"])
        self.assertTrue(result["architecture_docs"])
        self.assertFalse(result["docs_only"])

    def test_contract_docs(self) -> None:
        result = classify(["docs/sdd/MERGE-GATE.md"])
        self.assertTrue(result["contract_docs"])
        self.assertFalse(result["docs_only"])

    def test_plugin_directory_is_code(self) -> None:
        result = classify(["plugins/data_sandbox/plugin.py"])
        self.assertTrue(result["code"])
        self.assertTrue(result["tests_required"])
        self.assertFalse(result["docs_only"])

    def test_unknown_non_doc_path_defaults_to_code(self) -> None:
        result = classify(["new_area/module.py"])
        self.assertTrue(result["code"])
        self.assertTrue(result["tests_required"])
        self.assertFalse(result["docs_only"])

    def test_code_and_schema(self) -> None:
        result = classify(["services/scheduler/worker.py", "deploy/sql/060_x.sql"])
        self.assertTrue(result["code"])
        self.assertTrue(result["schema"])
        self.assertTrue(result["tests_required"])

    def test_v2_risk_classes_cover_high_risk_surfaces(self) -> None:
        result = classify_risk([
            "services/security/authz.py",
            "deploy/sql/060_x.sql",
            "routes/auth.py",
            "scripts/code_sandbox.py",
            "Dockerfile",
            "scripts/precheck_change_size.py",
        ])
        self.assertTrue({
            "AUTH_SECURITY",
            "DATA_SCHEMA",
            "DEPLOY_DEPENDENCY",
            "EXECUTION_BOUNDARY",
            "GATE_SELF",
            "PUBLIC_CONTRACT",
        }.issubset(set(result["classes"])))
        self.assertTrue(result["matches"])

    def test_v2_risk_report_is_order_independent(self) -> None:
        paths = [
            "scripts/precheck_change_size.py",
            "services/security/authz.py",
        ]
        self.assertEqual(
            classify_risk(paths),
            classify_risk(list(reversed(paths))),
        )

    def test_changed_modules_use_stable_buckets(self) -> None:
        self.assertEqual(
            changed_modules([
                "services/security/authz.py",
                "services/scheduler/worker.py",
                "code_rag/edit_context.py",
                "tests/test_a.py",
            ]),
            ["code_rag", "services/scheduler", "services/security", "tests"],
        )

    def test_test_path_detection(self) -> None:
        self.assertTrue(is_test_path("tests/test_case.py"))
        self.assertTrue(is_test_path("services/foo/test_service.py"))
        self.assertTrue(is_test_path("pipeline/main.test.nf"))
        self.assertFalse(is_test_path("docs/testing/test-runner.md"))
        self.assertFalse(is_test_path("services/foo/service.py"))


if __name__ == "__main__":
    unittest.main()
