"""P0.11 multi-model plugin binding smoke tests."""

from __future__ import annotations

import json
import unittest

from scripts.multi_model_plugin_smoke import FAKE_ENV, run_smoke


class MultiModelPluginSmokeTest(unittest.TestCase):
    def test_three_plugins_have_independent_provider_model_and_key(self):
        report = run_smoke()
        self.assertTrue(report["ok"], report)
        self.assertEqual(len(report["plugins"]), 3)
        text = json.dumps(report)
        for secret in FAKE_ENV.values():
            self.assertNotIn(secret, text)

    def test_plugin_gateways_do_not_share_clients(self):
        from services.llm.plugin_binding import create_plugin_gateway
        from services.plugins import PluginRegistry
        from plugins.sdk import load_manifest
        from pathlib import Path

        registry = PluginRegistry().load()
        a = create_plugin_gateway(registry.get("claim-verifier-nli"), environ=FAKE_ENV)
        b = create_plugin_gateway(load_manifest(Path("plugins/bayes_lab/plugin.toml")), environ=FAKE_ENV)
        self.assertIsNot(a.client, b.client)
        self.assertNotEqual(a.model, b.model)
        self.assertNotEqual(a.client.api_key, b.client.api_key)


if __name__ == "__main__":
    unittest.main()
