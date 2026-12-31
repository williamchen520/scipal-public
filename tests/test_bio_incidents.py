"""K6.5: incident classification and API routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_incidents import classify_error, incident_id_for


class IncidentClassifyTest(unittest.TestCase):
    def test_transient_is_retryable(self):
        self.assertEqual(classify_error("site_runner_error"), ("transient_infrastructure", True))
        self.assertEqual(classify_error("hpc_timeout"), ("transient_infrastructure", True))

    def test_deterministic_and_unknown_are_not_retryable(self):
        self.assertEqual(classify_error("scanpy_step_failed"), ("deterministic_code", False))
        self.assertEqual(classify_error("something_else"), ("unknown", False))

    def test_automatic_incident_id_is_stable(self):
        first = incident_id_for("run_1", "step_qc", "timeout")
        second = incident_id_for("run_1", "step_qc", "timeout")
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("inc_auto_"))
        self.assertNotEqual(first, incident_id_for("run_1", "step_qc", "tool_error"))

    def test_contract_and_data_are_not_retryable(self):
        self.assertEqual(classify_error("parameter_range"), ("input_contract", False))
        self.assertEqual(classify_error("hash_mismatch"), ("data", False))


class IncidentRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_incident(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.IncidentRegistry") as registry:
            registry.return_value.report.return_value = {"incident_id": "inc_1"}
            response = self.client.post("/api/bio/incidents", json={"error_code": "timeout"})
        self.assertEqual(response.status_code, 201)

    def test_list_incidents(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.IncidentRegistry") as registry:
            registry.return_value.list_incidents.return_value = [{"incident_id": "inc_1", "status": "open"}]
            response = self.client.get("/api/bio/incidents?status=open")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["incidents"][0]["incident_id"], "inc_1")
        registry.return_value.list_incidents.assert_called_once_with("ws_1", status="open")

    def test_list_incident_repairs(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.IncidentRegistry") as registry:
            registry.return_value.get_incident.return_value = {"incident_id": "inc_1"}
            registry.return_value.list_repairs.return_value = [{"repair_id": "rep_1"}]
            response = self.client.get("/api/bio/incidents/inc_1/repairs")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["repairs"][0]["repair_id"], "rep_1")

    def test_repair_create(self):
        payload = {"kind": "retry"}
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.IncidentRegistry") as registry:
            registry.return_value.add_repair.return_value = {"repair_id": "rep_1"}
            response = self.client.post(
                "/api/bio/incidents/inc_1/repairs", json=payload
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["repair_id"], "rep_1")
        registry.return_value.add_repair.assert_called_once_with(
            "ws_1", "u1", "inc_1", payload
        )

    def test_repair_approve_close_and_resume(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.IncidentRegistry") as registry:
            registry.return_value.approve_repair.return_value = {
                "repair_id": "rep_1",
                "status": "approved",
            }
            registry.return_value.close_incident.return_value = {
                "incident_id": "inc_1",
                "status": "closed",
            }
            registry.return_value.resume_incident.return_value = {
                "incident_id": "inc_1",
                "status": "open",
            }
            approved = self.client.post("/api/bio/repairs/rep_1/approve", json={})
            closed = self.client.post("/api/bio/incidents/inc_1/close", json={})
            resumed = self.client.post("/api/bio/incidents/inc_1/resume", json={})
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(resumed.status_code, 201)
        registry.return_value.approve_repair.assert_called_once_with(
            "ws_1", "u1", "rep_1", {}
        )
        registry.return_value.close_incident.assert_called_once_with(
            "ws_1", "u1", "inc_1", {}
        )
        registry.return_value.resume_incident.assert_called_once_with(
            "ws_1", "u1", "inc_1", {}
        )

    def test_repair_approve_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/repairs/rep_1/approve", json={})
        self.assertEqual(response.status_code, 403)

    def test_close_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/incidents/inc_1/close", json={})
        self.assertEqual(response.status_code, 403)

    def test_resume_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/incidents/inc_1/resume", json={})
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
