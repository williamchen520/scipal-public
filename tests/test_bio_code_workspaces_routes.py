"""B6: code workspace route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.code_workspaces import CodeWorkspaceError


class CodeWorkspaceRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_workspace(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.create_workspace.return_value = {"code_workspace_id": "codews_1"}
            response = self.client.post("/api/bio/code-workspaces", json={"base_snapshot_id": "snap_1"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["code_workspace_id"], "codews_1")

    def test_create_workspace_error_code(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.create_workspace.side_effect = CodeWorkspaceError("bad", "invalid_request")
            response = self.client.post("/api/bio/code-workspaces", json={})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["code"], "invalid_request")

    def test_create_derivation(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.create_derivation.return_value = {"derivation_id": "deriv_1"}
            response = self.client.post("/api/bio/code-workspaces/codews_1/derivations", json={"patch": "x"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["derivation_id"], "deriv_1")

    def test_create_candidate_from_proposal(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.create_candidate_from_proposal.return_value = {
                "derivation_id": "deriv_prop",
                "test_status": "not_run",
            }
            response = self.client.post(
                "/api/bio/code-workspaces/codews_1/derivations",
                json={"proposal": {"proposal_id": "prop_1", "files": []}},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["derivation_id"], "deriv_prop")
        self.assertEqual(response.json["test_status"], "not_run")

    def test_list_derivations(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.get_workspace.return_value = {"code_workspace_id": "codews_1"}
            registry.return_value.list_derivations.return_value = [{"derivation_id": "deriv_1"}]
            response = self.client.get("/api/bio/code-workspaces/codews_1/derivations")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["derivations"][0]["derivation_id"], "deriv_1")

    def test_derivation_not_found(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.get_derivation.return_value = None
            response = self.client.get("/api/bio/code-derivations/nope")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
