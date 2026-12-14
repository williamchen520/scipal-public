"""SDD change classification tests."""

from __future__ import annotations

import unittest

from scripts.classify_changes import classify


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


if __name__ == "__main__":
    unittest.main()
