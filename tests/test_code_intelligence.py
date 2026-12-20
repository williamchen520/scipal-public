"""C2 Code Intelligence tools and bounded context tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.code_intelligence import CodeIntelligence


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CodeIntelligenceTest(unittest.TestCase):
    def _tools(self, root: Path) -> CodeIntelligence:
        _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        _write(root, "src/bio_demo/core.py", """
def helper():
    return 1

def run():
    return helper()
""")
        _write(root, "tests/test_core.py", """
from bio_demo.core import run

def test_run():
    assert run() == 1
""")
        return CodeIntelligence(root, snapshot_id="snap_1", commit="abc")

    def test_tools_return_bounded_package_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = self._tools(Path(tmp))
            self.assertIn("symbol_search", [item["name"] for item in tools.tool_catalog()])
            profile = tools.package_profile()
            self.assertEqual(profile["package_name"], "bio-demo")
            self.assertEqual(profile["snapshot_id"], "snap_1")
            hits = tools.symbol_search("run")
            self.assertTrue(hits["hits"])
            self.assertLessEqual(len(hits["hits"][0]["snippet"]["text"]), 1200)
            context = tools.symbol_context("run")
            self.assertTrue(context["found"])
            self.assertTrue(context["evidence"])
            self.assertTrue(any(item["relation"] in {"calls", "target"} for item in context["evidence"]))
            self.assertIn("tests/test_core.py", tools.refactor_impact("run")["tests"])
            self.assertTrue(tools.invoke("public_api")["public_api"])

    def test_context_composer_respects_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = self._tools(Path(tmp))
            bundle = tools.compose_context(["run"], budget_tokens=50)
            self.assertLessEqual(bundle["used_chars"], bundle["budget_chars"])
            self.assertTrue(bundle["evidence"])
            self.assertTrue(all("evidence_id" in item for item in bundle["evidence"]))

    def test_package_diff_reports_api_and_dependency_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = Path(tmp) / "before"
            after = Path(tmp) / "after"
            _write(before, "pyproject.toml", "[project]\nname = 'demo'\nversion = '1.0.0'\ndependencies = ['scanpy']\n")
            _write(after, "pyproject.toml", "[project]\nname = 'demo'\nversion = '2.0.0'\ndependencies = ['scanpy', 'anndata']\n")
            diff = CodeIntelligence(before).package_diff(CodeIntelligence(after))
            self.assertTrue(diff["version_changed"])
            self.assertIn("anndata", diff["dependencies_added"])

    def test_unknown_tool_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = self._tools(Path(tmp))
            with self.assertRaises(ValueError):
                tools.invoke("read_whole_package")


if __name__ == "__main__":
    unittest.main()
