"""Static binding extraction tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.code_graph_bindings import build_bindings, scan_source


class BindingExtractionTests(unittest.TestCase):
    def test_decorator_registry_and_env(self) -> None:
        source = """import importlib
import os
from importlib.metadata import entry_points
from mcp.server.mcpserver import MCPServer
mcp = MCPServer("x")

@mcp.tool(description="demo")
def demo_tool() -> None:
    pass

def load() -> None:
    os.environ.get("SCIPAL_INGEST_TRACKING")
    importlib.import_module("services.foo")
    getattr(object, "bar")
    entry_points()
    registry.register_parser("jats")

class registry:
    @staticmethod
    def register_parser(name):
        pass
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.py"
            path.write_text(source, encoding="utf-8")
            rows = scan_source("sample", path, {"sample"})
        kinds = {row["kind"] for row in rows}
        self.assertIn("decorator", kinds)
        self.assertIn("registry", kinds)
        self.assertIn("env", kinds)
        self.assertTrue(any(row["name"] == "mcp.tool" for row in rows))
        self.assertTrue(any(row["name"] == "SCIPAL_INGEST_TRACKING" for row in rows))
        self.assertTrue(any(row["kind"] == "dynamic_import" for row in rows))
        self.assertTrue(any(row["kind"] == "dynamic_getattr" for row in rows))
        self.assertTrue(any(row["kind"] == "unresolved_dynamic" for row in rows))

    def test_repo_binding_map_has_plugin_surface(self) -> None:
        model = build_bindings({})
        self.assertGreater(model["stats"]["bindings"], 0)
        self.assertIn("decorator", model["stats"]["by_kind"])
        self.assertTrue(any("mcp.tool" in row["name"] for row in model["bindings"]))


if __name__ == "__main__":
    unittest.main()
