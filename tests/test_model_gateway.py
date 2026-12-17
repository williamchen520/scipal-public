"""P0.17 Model Gateway fail-closed egress policy."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from services.llm.model_gateway import ModelGateway, ModelGatewayError


class FakeClient:
    def __init__(self, provider: str = "ollama") -> None:
        self.provider = provider
        self.model = "fake-model"
        self.host = "http://model.test"
        self.calls = []

    def is_available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["fake-model"]

    def chat(self, system_prompt, user_prompt, **kwargs):
        self.calls.append(("chat", system_prompt, user_prompt, kwargs))
        return "ok"

    def chat_json(self, system_prompt, user_prompt, **kwargs):
        self.calls.append(("chat_json", system_prompt, user_prompt, kwargs))
        return {"ok": True}


class ModelGatewayTest(unittest.TestCase):
    def test_local_provider_allows_data(self):
        client = FakeClient("ollama")
        gateway = ModelGateway(client, data_class="raw", local_only=True)
        self.assertEqual(gateway.chat("s", "u"), "ok")
        self.assertEqual(client.calls[0][0], "chat")

    def test_cloud_requires_local_only_opt_out(self):
        client = FakeClient("openai")
        gateway = ModelGateway(client, data_class="public", local_only=True)
        with self.assertRaises(ModelGatewayError) as ctx:
            gateway.chat("s", "u", license_value="CC BY")
        self.assertEqual(ctx.exception.code, "local_only")

    def test_cloud_requires_public_data_class(self):
        client = FakeClient("openai")
        gateway = ModelGateway(client, data_class="unknown", local_only=False)
        with self.assertRaises(ModelGatewayError) as ctx:
            gateway.chat("s", "u", license_value="CC BY")
        self.assertEqual(ctx.exception.code, "data_class_denied")

    def test_cloud_requires_exportable_license(self):
        client = FakeClient("openai")
        gateway = ModelGateway(client, data_class="public", local_only=False)
        with self.assertRaises(ModelGatewayError) as ctx:
            gateway.chat("s", "u", license_value="CC BY-NC")
        self.assertEqual(ctx.exception.code, "license_not_exportable")

    def test_cloud_public_export_delegates(self):
        client = FakeClient("openai")
        gateway = ModelGateway(client, data_class="public", local_only=False)
        self.assertEqual(gateway.chat("s", "u", license_value="CC BY"), "ok")
        self.assertEqual(gateway.chat_json("s", "u", license_value="CC BY"), {"ok": True})
        self.assertEqual([item[0] for item in client.calls], ["chat", "chat_json"])

    def test_cloud_chat_json_is_blocked(self):
        client = FakeClient("openai")
        gateway = ModelGateway(client, data_class="unknown", local_only=False)
        with self.assertRaises(ModelGatewayError):
            gateway.chat_json("s", "u", license_value="CC BY")
        self.assertEqual(client.calls, [])

    def test_local_only_defaults_on(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            gateway = ModelGateway(FakeClient("openai"))
        self.assertTrue(gateway.local_only)


if __name__ == "__main__":
    unittest.main()
