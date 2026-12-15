"""W6: Research / Regulated mode policy and human gate."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_modes import policy_for, validate_mode


class BioModePolicyTest(unittest.TestCase):
    def test_research_policy(self):
        policy = policy_for("research")
        self.assertEqual(policy["gates"], ["plan", "qc", "report", "release"])
        self.assertFalse(policy["agent_may_approve"])

    def test_regulated_policy_adds_gates(self):
        policy = policy_for("regulated")
        self.assertIn("data_site", policy["gates"])
        self.assertIn("case_lock", policy["gates"])
        self.assertFalse(policy["agent_may_approve"])

    def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            validate_mode("clinical")


class BioModeRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_get_mode_policy(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case_mode.return_value = {"case_id": "case_1", "mode": "research"}
            response = self.client.get("/api/bio/cases/case_1/mode")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mode"], "research")

    def test_mode_change_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/cases/case_1/mode", json={"mode": "regulated"})
        self.assertEqual(response.status_code, 403)

    def test_mode_change(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.set_case_mode.return_value = {"mode": "regulated"}
            response = self.client.post("/api/bio/cases/case_1/mode", json={"mode": "regulated"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mode"], "regulated")


if __name__ == "__main__":
    unittest.main()
