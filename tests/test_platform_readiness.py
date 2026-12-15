"""K7: platform readiness summary."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.platform_readiness import build_readiness


class ReadinessReportTest(unittest.TestCase):
    def test_not_ready_with_blockers_and_limits(self):
        report = build_readiness("ws_1", {"contract_approved": 1, "release_approved": 0, "validation_l2_approved": 0,
                                          "validation_l2_tool_count": 1, "incidents_open": 2},
                                 [{"rag_id": "tool_docs", "status": "active"},
                                  {"rag_id": "literature", "status": "offline"}], env={})
        self.assertEqual(report["status"], "not_ready")
        self.assertIn("approved_tool_release", report["blockers"])
        self.assertIn("literature_provider", report["blockers"])
        self.assertTrue(any(item["id"] == "b4_instrument" for item in report["known_limits"]))
        self.assertNotIn("multi_tool_validation", report["blockers"])
        self.assertTrue(any(item["id"] == "multi_tool_validation" for item in report["external_requirements"]))

    def test_ready_requires_all_core_checks(self):
        report = build_readiness("ws_1", {"contract_approved": 1, "release_approved": 1, "validation_l2_approved": 1,
                                          "validation_l2_tool_count": 2, "incidents_open": 0},
                                 [{"rag_id": "tool_docs", "status": "active"},
                                  {"rag_id": "literature", "status": "active"}],
                                 env={"SCIPAL_INTERNAL_TOKEN": "secret"})
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["blockers"], [])
        self.assertIn("external_requirements", report)


class ReadinessRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_route(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.platform_readiness", return_value={"status": "not_ready"}) as readiness:
            response = self.client.get("/api/bio/platform/readiness")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "not_ready")
        readiness.assert_called_once_with("ws_1")


if __name__ == "__main__":
    unittest.main()
