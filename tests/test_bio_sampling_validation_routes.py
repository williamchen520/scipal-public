"""S2: sampling/validation/promotion routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_validation import ValidationError


class BioSamplingValidationRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_list_sampling_plan(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as cases, \
             mock.patch("routes.bio.SamplingRegistry") as sampling:
            cases.return_value.get_case.return_value = {"case_id": "case_1"}
            sampling.return_value.create_plan.return_value = {"sampling_plan_id": "sp_1"}
            sampling.return_value.list_plans.return_value = [{"sampling_plan_id": "sp_1"}]
            created = self.client.post("/api/bio/cases/case_1/sampling-plans", json={"tier": "L2"})
            listed = self.client.get("/api/bio/cases/case_1/sampling-plans")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(listed.status_code, 200)
        payload = sampling.return_value.create_plan.call_args.args[2]
        self.assertEqual(payload["case_id"], "case_1")

    def test_create_list_manifest(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as cases, \
             mock.patch("routes.bio.SamplingRegistry") as sampling:
            cases.return_value.get_case.return_value = {"case_id": "case_1"}
            sampling.return_value.create_manifest.return_value = {"sampling_manifest_id": "sm_1"}
            sampling.return_value.list_manifests.return_value = [{"sampling_manifest_id": "sm_1"}]
            created = self.client.post("/api/bio/cases/case_1/sampling-manifests", json={"sampling_plan_id": "sp_1"})
            listed = self.client.get("/api/bio/cases/case_1/sampling-manifests")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(listed.status_code, 200)

    def test_create_validation(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.ValidationRegistry") as validation:
            validation.return_value.create_validation.return_value = {"validation_id": "val_1"}
            response = self.client.post("/api/bio/runs/run_1/validation-records", json={"tier": "L2"})
        self.assertEqual(response.status_code, 201)
        payload = validation.return_value.create_validation.call_args.args[2]
        self.assertEqual(payload["run_id"], "run_1")

    def test_list_validation(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as cases, \
             mock.patch("routes.bio.ValidationRegistry") as validation:
            cases.return_value.get_case.return_value = {"case_id": "case_1"}
            validation.return_value.list_validations.return_value = [{"validation_id": "val_1"}]
            response = self.client.get("/api/bio/cases/case_1/validation-records")
        self.assertEqual(response.status_code, 200)

    def test_approval_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/validations/val_1/approve", json={})
        self.assertEqual(response.status_code, 403)

    def test_approval(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ValidationRegistry") as validation:
            validation.return_value.approve_validation.return_value = {"validation": {"status": "approved"}}
            response = self.client.post("/api/bio/validations/val_1/approve", json={"rationale": "L2 ok"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["validation"]["status"], "approved")

    def test_invalid_transition_maps_to_conflict(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ValidationRegistry") as validation:
            validation.return_value.approve_validation.side_effect = ValidationError("not awaiting", "validation_not_awaiting_approval")
            response = self.client.post("/api/bio/validations/val_1/approve", json={})
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
