"""S1.1: run step/checkpoint/branch routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_steps import BioStepError


class BioStepRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_list_steps(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.list_steps.return_value = [{"step_id": "s1"}]
            response = self.client.get("/api/bio/runs/run_1/steps")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["steps"][0]["step_id"], "s1")

    def test_initialize_steps(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.initialize_steps.return_value = [{"step_id": "s1"}]
            response = self.client.post("/api/bio/runs/run_1/steps", json={"contract": {"nodes": []}})
        self.assertEqual(response.status_code, 201)

    def test_approve_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/runs/run_1/steps/s1/approve", json={})
        self.assertEqual(response.status_code, 403)

    def test_approve(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.approve_step.return_value = {"step": {"gate_status": "approved"}}
            response = self.client.post("/api/bio/runs/run_1/steps/s1/approve", json={"rationale": "ok"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["step"]["gate_status"], "approved")

    def test_checkpoints(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.list_checkpoints.return_value = [{"checkpoint_id": "c1"}]
            response = self.client.get("/api/bio/runs/run_1/checkpoints")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["checkpoints"][0]["checkpoint_id"], "c1")

    def test_branch(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.create_branch.return_value = {"run_id": "bio_new", "run_version": 2}
            response = self.client.post("/api/bio/runs/run_1/branches", json={"base_step_id": "s1"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["run_id"], "bio_new")

    def test_step_error_mapping(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioStepRegistry") as registry:
            registry.return_value.approve_step.side_effect = BioStepError("gate required", "step_gate_required")
            response = self.client.post("/api/bio/runs/run_1/steps/s1/approve", json={})
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
