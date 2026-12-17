"""P0.5 independent plugin model bindings."""

from __future__ import annotations

import unittest
from pathlib import Path

from plugins.sdk import load_manifest
from services.plugins import PluginRegistry
from services.plugins.contracts import ManifestError, PluginManifest


class PluginModelBindingTest(unittest.TestCase):
    def test_repository_plugins_have_independent_bindings(self):
        registry = PluginRegistry().load()
        literature = registry.get("claim-verifier-nli")
        bio = load_manifest(Path("plugins/bayes_lab/plugin.toml"))
        self.assertEqual(literature.model_binding["provider"], "ollama")
        self.assertEqual(bio.model_binding["provider"], "openai")
        self.assertNotEqual(
            literature.model_binding["model"], bio.model_binding["model"],
        )
        self.assertNotEqual(
            literature.model_binding["api_key_ref"], bio.model_binding["api_key_ref"],
        )

    def test_two_manifests_keep_separate_bindings(self):
        first = PluginManifest.from_dict({
            "id": "literature-rag", "port": "retriever", "version": "1.0.0",
            "entrypoint": "plugins.adapters.echo:EchoPlugin",
            "license": "AGPL-3.0-only",
            "model_binding": {
                "provider": "ollama", "model": "lit-model",
                "api_key_ref": "LIT_MODEL_KEY",
            },
        })
        second = PluginManifest.from_dict({
            "id": "bio-agent", "port": "claim_verifier", "version": "1.0.0",
            "entrypoint": "plugins.adapters.echo:EchoPlugin",
            "license": "AGPL-3.0-only",
            "model_binding": {
                "provider": "openai", "model": "bio-model",
                "api_key_ref": "BIO_MODEL_KEY",
            },
        })
        self.assertEqual(first.model_binding["model"], "lit-model")
        self.assertEqual(second.model_binding["model"], "bio-model")
        self.assertNotEqual(first.model_binding, second.model_binding)

    def test_api_key_ref_must_be_env_name(self):
        with self.assertRaises(ManifestError):
            PluginManifest.from_dict({
                "id": "bad", "port": "echo", "version": "1.0.0",
                "entrypoint": "plugins.adapters.echo:EchoPlugin",
                "license": "AGPL-3.0-only",
                "model_binding": {"provider": "openai", "api_key_ref": "sk-real-key"},
            })
if __name__ == "__main__":
    unittest.main()
