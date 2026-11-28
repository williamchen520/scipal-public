import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.zenodo_deposit import ZenodoClient, build_metadata, load_token


class ZenodoDepositTest(unittest.TestCase):
    def test_build_metadata_has_no_secret(self):
        meta = build_metadata(
            {"artifact_id": "art_test"},
            {"claim_id": "claim_test", "claim_text": "claim"},
            creator="Wei Chen",
        )
        self.assertEqual(meta["creators"], [{"name": "Wei Chen"}])
        self.assertTrue(meta["prereserve_doi"])
        self.assertNotIn("token", str(meta).lower())

    def test_load_token_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token"
            path.write_text("secret-token", encoding="utf-8")
            with patch.dict(os.environ, {"ZENODO_TOKEN": ""}):
                self.assertEqual(load_token(path), "secret-token")

    def test_client_calls(self):
        client = ZenodoClient("secret", "https://example.invalid/api")
        response = Mock()
        response.json.return_value = {"id": 7, "doi": "10.1/x"}
        response.raise_for_status.return_value = None
        client.session.post = Mock(return_value=response)
        client.session.get = Mock(return_value=response)
        self.assertEqual(client.create({"title": "x"})["id"], 7)
        self.assertEqual(client.upload(7, "x.pdf", b"data", "application/pdf")["id"], 7)
        self.assertEqual(client.get(7)["id"], 7)
        self.assertEqual(client.publish(7)["doi"], "10.1/x")
        client.session.post.assert_called()

    def test_new_version_calls(self):
        client = ZenodoClient("secret", "https://example.invalid/api")
        post_response = Mock()
        post_response.json.return_value = {"links": {"latest_draft": "https://example.invalid/draft"}}
        post_response.raise_for_status.return_value = None
        get_response = Mock()
        get_response.json.return_value = {"id": 8, "links": {"latest_draft": "https://example.invalid/draft"}}
        get_response.raise_for_status.return_value = None
        client.session.post = Mock(return_value=post_response)
        client.session.get = Mock(return_value=get_response)
        draft = client.new_version(7)
        self.assertEqual(draft["id"], 8)


if __name__ == "__main__":
    unittest.main()
