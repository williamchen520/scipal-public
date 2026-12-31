"""P0.20 model boundary hard-constraint tests."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from services.llm.model_gateway import ModelGateway, ModelGatewayError
from services.review.llm_client import LLMClient, LLMError
from services.security.pseudonymization import Pseudonymizer


class FakeClient:
    def __init__(self, provider: str = "openai") -> None:
        self.provider = provider
        self.model = "boundary-model"
        self.host = (
            "https://8.8.8.8/v1"
            if provider == "openai"
            else "http://127.0.0.1:11434"
        )
        self.api_key = "sk-never-log-this"

    def is_available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return [self.model]

    def chat(self, *args, **kwargs):
        return "ok"

    def chat_json(self, *args, **kwargs):
        return {"ok": True}


class ModelBoundaryTest(unittest.TestCase):
    def test_cloud_export_is_blocked_by_default(self):
        gateway = ModelGateway(FakeClient("openai"), data_class="public", local_only=True)
        with self.assertRaises(ModelGatewayError) as ctx:
            gateway.chat("system prompt", "user prompt", license_value="CC BY")
        self.assertEqual(ctx.exception.code, "local_only")

    def test_non_public_and_phi_are_never_sent(self):
        for data_class in ("raw", "sensitive", "phi"):
            gateway = ModelGateway(FakeClient("openai"), data_class=data_class, local_only=False)
            with self.assertRaises(ModelGatewayError):
                gateway.chat("s", "u", license_value="CC BY")

    def test_pseudonymized_model_input_contains_no_real_id(self):
        gateway = ModelGateway(FakeClient("ollama"), data_class="internal", local_only=True)
        pseudonymizer = Pseudonymizer(master_key="boundary-key")
        record = {"sample_id": "PATIENT-SAMPLE-001", "count": 2, "real_name": "Alice"}
        payload = pseudonymizer.deidentify_record(
            record, study_id="study-1", allowed_fields=["sample_id", "count"],
        )
        text = json.dumps(payload, sort_keys=True)
        self.assertNotIn("PATIENT-SAMPLE-001", text)
        self.assertNotIn("Alice", text)
        self.assertIn("psn_", text)

    def test_missing_local_model_fails_closed(self):
        client = LLMClient(provider="ollama", model="missing", max_retries=1, retry_delay=0)
        with mock.patch.object(client, "is_available", return_value=False), \
             mock.patch("services.review.llm_client.requests.post") as post:
            with self.assertRaises(LLMError):
                client.chat("system", "user")
        post.assert_not_called()

    def test_safe_audit_metadata_excludes_prompt_and_key(self):
        gateway = ModelGateway(FakeClient("openai"), data_class="public", local_only=False)
        metadata = gateway.audit_metadata(
            run_id="run_1", plugin_id="plugin_a", data_class="public",
            status="completed", token_count=12, pseudonym_key_version="v1",
        )
        text = json.dumps(metadata, sort_keys=True)
        self.assertNotIn("sk-never-log-this", text)
        self.assertNotIn("system prompt", text)
        self.assertNotIn("user prompt", text)
        self.assertNotIn("api_key", metadata)
        self.assertEqual(metadata["run_id"], "run_1")
        self.assertEqual(metadata["plugin_id"], "plugin_a")
        self.assertEqual(metadata["data_class"], "public")
        self.assertEqual(metadata["token_count"], 12)


if __name__ == "__main__":
    unittest.main()
