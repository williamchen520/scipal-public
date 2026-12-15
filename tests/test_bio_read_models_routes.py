"""W1.0: case/cockpit read model routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint


class BioReadModelRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_case_runs(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case.return_value = {"case_id": "case_1"}
            registry.return_value.list_runs.return_value = [{"run_id": "run_1"}]
            response = self.client.get("/api/bio/cases/case_1/runs")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["runs"][0]["run_id"], "run_1")

    def test_case_task_graphs(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case.return_value = {"case_id": "case_1"}
            registry.return_value.list_task_graphs.return_value = [{"task_graph_id": "tg_1"}]
            response = self.client.get("/api/bio/cases/case_1/task-graphs")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["task_graphs"][0]["task_graph_id"], "tg_1")

    def test_case_reports_reviews_and_traces(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case.return_value = {"case_id": "case_1"}
            registry.return_value.list_reports.return_value = [{"report_id": "report_1"}]
            registry.return_value.list_reviews.return_value = [{"review_id": "review_1"}]
            registry.return_value.list_decision_traces.return_value = [{"trace_id": "trace_1"}]
            reports = self.client.get("/api/bio/cases/case_1/reports")
            reviews = self.client.get("/api/bio/cases/case_1/reviews")
            traces = self.client.get("/api/bio/cases/case_1/decision-traces")
        self.assertEqual(reports.status_code, 200)
        self.assertEqual(reviews.status_code, 200)
        self.assertEqual(traces.status_code, 200)

    def test_observations(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.list_observations.return_value = [{"sequence": 1}]
            response = self.client.get("/api/bio/runs/run_1/observations")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["observations"][0]["sequence"], 1)

    def test_tool_releases(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.list.return_value = [{"tool_id": "t1"}]
            response = self.client.get("/api/bio/tool-releases")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["tool_releases"][0]["tool_id"], "t1")

    def test_case_not_found(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case.return_value = None
            response = self.client.get("/api/bio/cases/nope/runs")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
