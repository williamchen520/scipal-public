"""B8: BioCase/TaskGraph/Report route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.bio_cases import BioCaseError


class BioCaseRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_case(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.create_case.return_value = {"case_id": "case_1"}
            response = self.client.post("/api/bio/cases", json={"title": "QC"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["case_id"], "case_1")

    def test_create_task_graph(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.create_task_graph.return_value = {"task_graph_id": "tg_1"}
            response = self.client.post("/api/bio/cases/case_1/task-graphs", json={"graph": {"nodes": [], "edges": []}})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["task_graph_id"], "tg_1")

    def test_approve_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/task-graphs/tg_1/approve")
        self.assertEqual(response.status_code, 403)

    def test_observation(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.add_observation.return_value = {"observation_id": "obs_1"}
            response = self.client.post("/api/bio/observations", json={"run_id": "run_1", "sequence": 1})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["observation_id"], "obs_1")

    def test_case_not_found(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.get_case.return_value = None
            response = self.client.get("/api/bio/cases/nope")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
