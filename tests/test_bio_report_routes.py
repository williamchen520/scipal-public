"""W4: report review/signoff routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_cases import BioCaseError


class BioReportRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_report_detail(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_report.return_value = {"report_id": "report_1"}
            response = self.client.get("/api/bio/reports/report_1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["report_id"], "report_1")

    def test_create_report(self):
        payload = {"case_id": "case_1", "title": "QC"}
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.create_report.return_value = {"report_id": "report_1"}
            response = self.client.post("/api/bio/reports", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["report_id"], "report_1")
        registry.return_value.create_report.assert_called_once_with(
            "ws_1", "u1", payload
        )

    def test_report_review_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/reports/report_1/review", json={"verdict": "supported"})
        self.assertEqual(response.status_code, 403)

    def test_report_review(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.review_report.return_value = {"report": {"status": "reviewed"}}
            response = self.client.post("/api/bio/reports/report_1/review", json={"verdict": "supported"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["report"]["status"], "reviewed")

    def test_signoff_requires_reviewed(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.signoff_report.side_effect = BioCaseError("not reviewed", "report_not_reviewed")
            response = self.client.post("/api/bio/reports/report_1/signoff")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["code"], "report_not_reviewed")

    def test_report_not_found(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_report.return_value = None
            response = self.client.get("/api/bio/reports/nope")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
