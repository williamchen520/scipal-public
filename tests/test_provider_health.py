"""K7.4: provider health refresh."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.provider_health import refresh_provider_health


class ProviderHealthTest(unittest.TestCase):
    def test_refresh_all_providers(self):
        with mock.patch("services.runtime.provider_health.list_providers", return_value=[{"rag_id": "docs"}, {"rag_id": "tool_docs"}, {"rag_id": ""}]), \
             mock.patch("services.runtime.provider_health.check_health", side_effect=[{"rag_id": "docs", "status": "active"}, {"rag_id": "tool_docs", "status": "active"}]) as check:
            result = refresh_provider_health()
        self.assertEqual([item["rag_id"] for item in result], ["docs", "tool_docs"])
        self.assertEqual(check.call_count, 2)


class ProviderHealthRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_route(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.refresh_provider_health", return_value=[{"rag_id": "docs", "status": "active"}]):
            response = self.client.post("/api/bio/platform/refresh-providers")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["providers"][0]["rag_id"], "docs")

    def test_route_requires_human(self):
        with mock.patch(
            "routes.bio.require_human_action",
            side_effect=Forbidden("human required"),
        ):
            response = self.client.post("/api/bio/platform/refresh-providers")
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
