"""C1 PackageGraph tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.package_graph import build_package_graph


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PackageGraphTest(unittest.TestCase):
    def test_python_graph_callers_callees_tests_and_public_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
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
            graph = build_package_graph(root, snapshot_id="snap_1", commit="abc")
            self.assertEqual(graph.package_name, "bio-demo")
            self.assertEqual(graph.snapshot_id, "snap_1")
            self.assertEqual(graph.commit, "abc")
            self.assertEqual([item["name"] for item in graph.public_api], ["run"])
            self.assertEqual(
                [item["node"]["name"] for item in graph.callers("run")],
                ["test_run"],
            )
            self.assertEqual(
                [item["node"]["name"] for item in graph.callees("run")],
                ["helper"],
            )
            self.assertEqual(graph.tests_for("run"), ["tests/test_core.py"])
            self.assertTrue(any(
                edge.relation == "imports" and edge.src != edge.dst
                for edge in graph.edges
            ))

    def test_r_graph_has_symbols_and_public_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "DESCRIPTION", "Package: bioR\nVersion: 0.1.0\n")
            _write(root, "NAMESPACE", "export(run)\n")
            _write(root, "R/run.R", "run <- function(x) { x }\n")
            graph = build_package_graph(root, snapshot_id="snap_r", commit="r1")
            self.assertEqual(graph.language, "r")
            self.assertEqual([item["name"] for item in graph.public_api], ["run"])
            self.assertTrue(any(node.name == "run" for node in graph.nodes))
            self.assertTrue(any(node.is_public for node in graph.nodes))

    def test_nextflow_graph_has_processes_and_workflows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "nextflow.config", "manifest {\n  name = 'bioflow'\n  version = '0.1.0'\n}\n")
            _write(root, "main.nf", """
workflow MAIN {
    println 'hello'
}

process FASTQC {
    script:
    'fastqc'
}
""")
            graph = build_package_graph(root, snapshot_id="snap_nf", commit="nf1")
            names = {node.name for node in graph.nodes}
            self.assertTrue({"MAIN", "FASTQC"} <= names)
            self.assertEqual(
                [item["name"] for item in graph.public_api],
                ["FASTQC", "MAIN"],
            )


if __name__ == "__main__":
    unittest.main()
