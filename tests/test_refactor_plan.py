"""C3 RefactorPlan tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.code_intelligence import CodeIntelligence
from code_rag.refactor_plan import build_refactor_plan


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class RefactorPlanTest(unittest.TestCase):
    def _tools(self) -> CodeIntelligence:
        root = Path(self.tmp.name)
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

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_split_plan_lists_shim_imports_manifest_and_tests(self):
        tools = self._tools()
        plan = build_refactor_plan(
            tools, "split", source="src/bio_demo/core.py",
            parts={
                "src/bio_demo/run.py": ["run"],
                "src/bio_demo/helper.py": ["helper"],
            },
        )
        self.assertEqual(plan["operation"], "split")
        self.assertEqual(plan["status"], "planned")
        self.assertEqual(plan["shim"]["exports"], ["helper", "run"])
        self.assertEqual(len(plan["import_rewrites"]), 2)
        self.assertIn("tests/test_core.py", plan["tests"])
        self.assertIn("tests/test_core.py", plan["affected_files"])
        self.assertFalse(plan["writes_production"])
        self.assertTrue(plan["requires_approval"])
        self.assertEqual(plan["snapshot_id"], "snap_1")
        self.assertEqual(
            (Path(self.tmp.name) / "src/bio_demo/core.py").read_text(encoding="utf-8"),
            "\ndef helper():\n    return 1\n\ndef run():\n    return helper()\n",
        )

    def test_move_plan_keeps_compatibility_shim(self):
        tools = self._tools()
        plan = build_refactor_plan(
            tools, "move", source="src/bio_demo/core.py",
            target="src/bio_demo/runtime.py",
        )
        self.assertEqual(plan["shim"]["from_path"], "src/bio_demo/runtime.py")
        self.assertIn("src/bio_demo/runtime.py", plan["import_rewrites"][0]["to"])
        self.assertIn("tests/test_core.py", plan["affected_files"])

    def test_rename_and_delete_plans_include_impact(self):
        tools = self._tools()
        rename = build_refactor_plan(
            tools, "rename", source="run", target="execute",
        )
        self.assertEqual(rename["shim"], {
            "kind": "symbol_alias", "old": "run", "new": "execute",
        })
        self.assertIn("tests/test_core.py", rename["tests"])
        self.assertIn("test_run", [item["node"]["name"] for item in rename["evidence"]] + [
            item["node"]["name"] for item in tools.graph.callers("run")
        ])
        delete = build_refactor_plan(tools, "delete", source="helper")
        self.assertEqual(delete["shim"], None)
        self.assertTrue(delete["risks"])


if __name__ == "__main__":
    unittest.main()
