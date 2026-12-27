from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from plugins.sdk import load_manifest
from scripts.new_plugin import main as new_plugin_main
from scripts.new_plugin import scaffold, scaffold_sdk


class NewPluginTest(unittest.TestCase):
    def test_scaffold_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = scaffold("demo_plugin", root / "plugins")
            manifest = load_manifest(target / "plugin.toml")
            self.assertEqual(manifest.plugin_id, "demo_plugin")
            self.assertFalse(manifest.enabled)
            self.assertIn("def register", (target / "plugin.py").read_text(encoding="utf-8"))

    def test_invalid_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                scaffold("Bad-ID", Path(tmp))

    def test_sdk_scaffold_loads_manifest_and_port(self):
        from services.plugins import PluginRegistry

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "plugins"
            targets = scaffold_sdk("demo_sdk", root)
            registry = PluginRegistry(root).load()
            manifest = registry.get("demo_sdk")
            port = registry.get_port("demo_sdk")
        self.assertEqual(len(targets), 3)
        self.assertEqual(manifest.id, "demo_sdk")
        self.assertEqual(manifest.status, "candidate")
        self.assertEqual(port.id, "demo_sdk")

    def test_cli_defaults_to_sdk_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "plugins"
            code = new_plugin_main(["--id", "demo_cli", "--dest", str(root)])
            self.assertEqual(code, 0)
            self.assertTrue((root / "manifests" / "demo_cli.yaml").is_file())
            self.assertTrue((root / "ports" / "demo_cli.json").is_file())
            self.assertTrue((root / "adapters" / "demo_cli.py").is_file())
