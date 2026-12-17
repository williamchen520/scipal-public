"""P0.8 plugin manifest / registry checks."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from plugins.sdk import load_manifest
from services.plugins import PluginRegistry
from services.plugins.contracts import ManifestError, PluginManifest


class PluginManifestRegistryTest(unittest.TestCase):
    def test_registry_discovers_real_plugins_and_echo_test_plugin(self):
        registry = PluginRegistry().load()
        plugins = registry.list_plugins()
        ids = {item["id"] for item in plugins}
        self.assertGreaterEqual(len(ids), 3)
        self.assertTrue({"echo", "claim-verifier-rule", "retriever-bm25"} <= ids)
        for plugin in plugins:
            self.assertIn("kind", plugin)
            self.assertIn("data_scopes", plugin)
            self.assertIn("health", plugin)
            self.assertIn("audit", plugin)
        self.assertEqual(registry.get("echo").kind, "tool")
        self.assertEqual(registry.get("retriever-bm25").kind, "rag")

    def test_registry_discovers_manifest_from_directory_not_hardcoded_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(Path("plugins/ports"), root / "ports")
            (root / "manifests").mkdir()
            shutil.copy("plugins/manifests/echo.yaml", root / "manifests/echo.yaml")
            (root / "manifests/extra.yaml").write_text(
                "\n".join([
                    "id: extra-test-plugin",
                    "port: echo",
                    "version: 0.1.0",
                    "entrypoint: plugins.adapters.echo:EchoPlugin",
                    "license: AGPL-3.0-only",
                    "kind: tool",
                    "data_scopes: [public]",
                    "health:",
                    "  mode: local",
                    "audit:",
                    "  required: true",
                ]),
                encoding="utf-8",
            )
            registry = PluginRegistry(root).load()
            ids = {item["id"] for item in registry.list_plugins()}
            self.assertIn("extra-test-plugin", ids)
            self.assertIn("echo", ids)

    def test_toml_manifests_declare_kind_scopes_health_audit(self):
        sandbox = load_manifest(Path("plugins/data_sandbox/plugin.toml"))
        bayes = load_manifest(Path("plugins/bayes_lab/plugin.toml"))
        self.assertEqual(sandbox.kind, "tool")
        self.assertEqual(sandbox.data_scopes, ["local"])
        self.assertTrue(sandbox.health.get("mode"))
        self.assertTrue(sandbox.audit.get("required"))
        self.assertEqual(bayes.kind, "agent")

    def test_invalid_kind_is_rejected(self):
        with self.assertRaises(ManifestError):
            PluginManifest.from_dict({
                "id": "bad-kind", "port": "echo", "version": "0.1.0",
                "entrypoint": "plugins.adapters.echo:EchoPlugin",
                "license": "AGPL-3.0-only", "kind": "unknown",
            })


if __name__ == "__main__":
    unittest.main()
