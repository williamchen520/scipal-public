"""P0.8 plugin manifest / registry checks."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from plugins.sdk import load_manifest
from services.plugins import PluginRegistry
from services.plugins.contracts import ManifestError, PluginManifest, version_matches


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

    def test_lifecycle_dependencies_and_permissions_are_validated(self):
        manifest = PluginManifest.from_dict({
            "id": "echo-child", "port": "echo", "version": "0.1.0",
            "entrypoint": "plugins.adapters.echo:EchoPlugin",
            "license": "AGPL-3.0-only", "status": "deprecated",
            "depends_on": [{"plugin_id": "echo", "version": ">=0.1.0"}],
            "permissions": {"network": True, "read_files": False},
        })
        self.assertEqual(manifest.status, "deprecated")
        self.assertEqual(manifest.depends_on[0]["plugin_id"], "echo")
        self.assertTrue(manifest.permissions["network"])
        self.assertFalse(manifest.permissions["write_files"])
        self.assertTrue(version_matches("0.2.0", ">=0.1.0,<1.0.0"))
        self.assertFalse(version_matches("1.0.0", ">=0.1.0,<1.0.0"))
        with self.assertRaises(ManifestError):
            PluginManifest.from_dict({
                "id": "bad-status", "port": "echo", "version": "0.1.0",
                "entrypoint": "plugins.adapters.echo:EchoPlugin",
                "license": "AGPL-3.0-only", "status": "unknown",
            })
        with self.assertRaises(ManifestError):
            PluginManifest.from_dict({
                "id": "bad-permission", "port": "echo", "version": "0.1.0",
                "entrypoint": "plugins.adapters.echo:EchoPlugin",
                "license": "AGPL-3.0-only", "permissions": {"root": True},
            })

    def _root_with_plugins(self, tmp: str, extra: dict[str, str]) -> Path:
        root = Path(tmp)
        shutil.copytree(Path("plugins/ports"), root / "ports")
        (root / "manifests").mkdir()
        shutil.copy("plugins/manifests/echo.yaml", root / "manifests/echo.yaml")
        for name, text in extra.items():
            (root / "manifests" / name).write_text(text, encoding="utf-8")
        return root

    def test_registry_checks_dependency_versions_and_compatibility_matrix(self):
        dependent = "\n".join([
            "id: echo-child", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "kind: tool",
            "depends_on:",
            "  - plugin_id: echo",
            "    version: \">=0.1.0\"",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            registry = PluginRegistry(self._root_with_plugins(tmp, {"child.yaml": dependent})).load()
            rows = registry.compatibility_matrix()
        self.assertTrue(any(row["plugin_id"] == "echo-child" and row["satisfied"] for row in rows))

    def test_registry_rejects_missing_mismatched_and_cyclic_dependencies(self):
        missing = "\n".join([
            "id: missing-child", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "depends_on:",
            "  - plugin_id: no-such-plugin", "    version: \">=0.1.0\"",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ManifestError):
                PluginRegistry(self._root_with_plugins(tmp, {"missing.yaml": missing})).load()
        mismatch = "\n".join([
            "id: mismatch-child", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "depends_on:",
            "  - plugin_id: echo", "    version: \">=9.0.0\"",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ManifestError):
                PluginRegistry(self._root_with_plugins(tmp, {"mismatch.yaml": mismatch})).load()
        cycle_a = "\n".join([
            "id: cycle-a", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "depends_on:",
            "  - plugin_id: cycle-b", "    version: \"*\"",
        ])
        cycle_b = "\n".join([
            "id: cycle-b", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "depends_on:",
            "  - plugin_id: cycle-a", "    version: \"*\"",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ManifestError):
                PluginRegistry(self._root_with_plugins(tmp, {"a.yaml": cycle_a, "b.yaml": cycle_b})).load()

    def test_retired_plugin_is_excluded_and_not_runnable(self):
        retired = "\n".join([
            "id: retired-echo", "port: echo", "version: 0.1.0",
            "entrypoint: plugins.adapters.echo:EchoPlugin",
            "license: AGPL-3.0-only", "status: retired",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            registry = PluginRegistry(self._root_with_plugins(tmp, {"retired.yaml": retired})).load()
            ids = {item["id"] for item in registry.list_plugins(include_retired=False)}
            self.assertNotIn("retired-echo", ids)
            self.assertIn("retired-echo", {item["id"] for item in registry.list_plugins()})
            with self.assertRaises(ManifestError):
                registry.load_adapter("retired-echo")


if __name__ == "__main__":
    unittest.main()
