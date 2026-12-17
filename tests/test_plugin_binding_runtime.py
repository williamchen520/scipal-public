"""P0.5/P0.11: manifest model_binding reaches the real plugin adapter."""

from __future__ import annotations

import unittest
from unittest import mock

from services.plugins import PluginRegistry


class _Gateway:
    model = "qwen2.5:3b"
    provider = "ollama"

    def is_available(self):
        return False


class PluginBindingRuntimeTest(unittest.TestCase):
    def test_registry_binds_manifest_to_adapter_gateway(self):
        registry = PluginRegistry().load()
        with mock.patch(
            "services.llm.plugin_binding.create_plugin_gateway",
            return_value=_Gateway(),
        ) as factory:
            adapter = registry.load_adapter("claim-verifier-nli")
        self.assertIsInstance(adapter.llm_client, _Gateway)
        factory.assert_called_once()
        self.assertEqual(
            factory.call_args.args[0].model_binding["provider"], "ollama"
        )
        self.assertEqual(
            factory.call_args.args[0].model_binding["model"], "qwen2.5:3b"
        )

    def test_explicit_client_is_not_replaced_by_binding(self):
        from plugins.adapters.claim_verifier_nli import LLMClaimVerifier

        client = _Gateway()
        adapter = LLMClaimVerifier(llm_client=client)
        registry = PluginRegistry().load()
        adapter.bind_manifest(registry.get("claim-verifier-nli"))
        self.assertIs(adapter.llm_client, client)


if __name__ == "__main__":
    unittest.main()
