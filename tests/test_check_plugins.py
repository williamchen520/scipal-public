from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_plugins import (
    check_manifest_declarations,
    check_plugin,
    check_plugin_model_gateway,
)


class CheckPluginsTest(unittest.TestCase):
    def test_rejects_core_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bad"
            root.mkdir()
            (root / "plugin.toml").write_text(
                'id="bad"\nversion="1"\ncore_api="1"\nentrypoint="bad.plugin:register"\n',
                encoding="utf-8",
            )
            (root / "plugin.py").write_text("from services.db.pg_pool import pg_connection\n", encoding="utf-8")
            errors = check_plugin(root)
            self.assertTrue(any("core internal" in error for error in errors))

    def test_data_plugin_passes(self):
        root = Path("plugins/data_sandbox")
        self.assertEqual(check_plugin(root), [])

    def test_model_gateway_guard_rejects_direct_llmclient(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.py"
            path.write_text(
                "from services.review.llm_client import LLMClient\nLLMClient()\n",
                encoding="utf-8",
            )
            errors = check_plugin_model_gateway(path)
        self.assertTrue(any("LLMClient" in error for error in errors))

    def test_model_gateway_guard_rejects_direct_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.py"
            path.write_text('url = "http://localhost:11434/api/chat"\n', encoding="utf-8")
            errors = check_plugin_model_gateway(path)
        self.assertTrue(any("model endpoint" in error for error in errors))

    def test_repository_plugins_use_gateway(self):
        for path in sorted(Path("plugins").rglob("*.py")):
            self.assertEqual(check_plugin_model_gateway(path), [], str(path))

    def test_rejects_missing_manifest_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bad"
            root.mkdir()
            (root / "plugin.toml").write_text(
                'id="bad"\nversion="1"\ncore_api="1"\n'
                'entrypoint="bad.plugin:register"\n',
                encoding="utf-8",
            )
            (root / "plugin.py").write_text("def register(ctx):\n    return None\n", encoding="utf-8")
            errors = check_plugin(root)
        joined = "\n".join(errors)
        self.assertIn("missing data_scopes", joined)
        self.assertIn("missing health", joined)
        self.assertIn("audit.required", joined)
        self.assertIn("missing capabilities", joined)


if __name__ == "__main__":
    unittest.main()
