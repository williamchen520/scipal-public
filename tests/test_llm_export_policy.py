"""ETH-05: cloud LLM export policy."""

import unittest

from services.llm.export_policy import filter_env_for_cloud, may_export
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

    def test_cloud_client_blocks_nc(self) -> None:
        client = LLMClient(provider="openai", api_key="x")
        client._available = True
        with self.assertRaises(PermissionError):
            client.chat("s", "u", license_value="CC BY-NC")


if __name__ == "__main__":
    unittest.main()
