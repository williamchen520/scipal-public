"""ETH-05: cloud LLM export policy."""

import unittest

from services.llm.export_policy import filter_env_for_cloud, is_cloud, may_export
from services.llm.model_gateway import ModelGateway, ModelGatewayError
from services.review.llm_client import LLMClient


class ExportPolicyTest(unittest.TestCase):
    def test_open_license_allowed(self) -> None:
        self.assertTrue(may_export("CC BY 4.0"))

    def test_nc_nd_unknown_blocked(self) -> None:
        for value in ("CC BY-NC", "CC BY-ND", "unknown", ""):
            self.assertFalse(may_export(value), value)

    def test_user_upload_blocked_even_with_cc(self) -> None:
        self.assertFalse(may_export("CC BY", source="user-upload"))

    def test_explicit_confirmation_allows(self) -> None:
        self.assertTrue(may_export("CC BY-NC", confirmed=True))

    def test_cloud_env_drops_nc(self) -> None:
        env = {
            "paragraphs": [
                {"paper_id": "p1", "license": "CC BY-NC", "text": "x"},
                {"paper_id": "p2", "license": "CC BY", "text": "y"},
                {"paper_id": "p3", "text": "legacy"},
            ],
            "parent_contexts": [{"paper_id": "p1", "text": "section"}],
        }
        out = filter_env_for_cloud(env, "openai")
        self.assertEqual([p["paper_id"] for p in out["paragraphs"]], ["p2", "p3"])
        self.assertEqual(out["parent_contexts"], [])

    def test_local_env_keeps_nc(self) -> None:
        env = {"paragraphs": [{"paper_id": "p1", "license": "CC BY-NC"}], "parent_contexts": []}
        self.assertEqual(len(filter_env_for_cloud(env, "ollama")["paragraphs"]), 1)

    def test_cloud_uses_actual_host(self) -> None:
        self.assertTrue(is_cloud("ollama", "https://8.8.8.8/v1"))
        self.assertFalse(is_cloud("openai", "http://127.0.0.1:8000/v1"))
        self.assertFalse(is_cloud("custom", "http://10.0.0.5:8000"))
        self.assertFalse(is_cloud("openai", "http://localhost:11434/v1"))
        self.assertTrue(is_cloud("openai"))
        self.assertFalse(is_cloud("ollama"))

    def test_filter_uses_actual_host(self) -> None:
        def env():
            return {
                "paragraphs": [
                    {"paper_id": "p1", "license": "CC BY-NC", "text": "x"},
                    {"paper_id": "p2", "license": "CC BY", "text": "y"},
                ],
                "parent_contexts": [{"paper_id": "p1", "text": "section"}],
            }

        public = filter_env_for_cloud(env(), "ollama", "https://8.8.8.8/v1")
        self.assertEqual([p["paper_id"] for p in public["paragraphs"]], ["p2"])
        self.assertEqual(public["parent_contexts"], [])
        local = filter_env_for_cloud(env(), "openai", "http://127.0.0.1:8000/v1")
        self.assertEqual([p["paper_id"] for p in local["paragraphs"]], ["p1", "p2"])
        self.assertEqual(len(local["parent_contexts"]), 1)

    def test_cloud_client_blocks_nc(self) -> None:
        client = LLMClient(
            provider="openai",
            host="https://8.8.8.8/v1",
            api_key="x",
            max_retries=1,
            retry_delay=0,
        )
        client._available = True
        with self.assertRaises(PermissionError):
            client.chat("s", "u", license_value="CC BY-NC")

    def test_local_gateway_with_openai_provider_is_not_cloud(self) -> None:
        class Client:
            provider = "openai"
            model = "local-model"
            host = "http://127.0.0.1:8000/v1"

            def chat(self, *args, **kwargs):
                return "ok"

        gateway = ModelGateway(Client(), data_class="internal", local_only=False)
        self.assertEqual(gateway.chat("s", "u"), "ok")

    def test_public_host_with_ollama_provider_is_cloud(self) -> None:
        class Client:
            provider = "ollama"
            model = "m"
            host = "https://8.8.8.8/v1"

            def chat(self, *args, **kwargs):
                return "ok"

        gateway = ModelGateway(Client(), data_class="internal", local_only=True)
        with self.assertRaises(ModelGatewayError) as ctx:
            gateway.chat("s", "u")
        self.assertEqual(ctx.exception.code, "local_only")


if __name__ == "__main__":
    unittest.main()
