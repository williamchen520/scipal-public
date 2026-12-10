"""ETH-05: cloud LLM export policy."""

import unittest

from services.llm.export_policy import may_export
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

    def test_cloud_client_blocks_nc(self) -> None:
        client = LLMClient(provider="openai", api_key="x")
        client._available = True
        with self.assertRaises(PermissionError):
            client.chat("s", "u", license_value="CC BY-NC")


if __name__ == "__main__":
    unittest.main()
