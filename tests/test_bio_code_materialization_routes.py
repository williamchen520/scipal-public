"""H5 main-chain routes for H5 patch candidates and materializations."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.code_materializations import CodeMaterializationError


class CodeMaterializationRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "human"

    def test_create_derivation_from_h5_patch_proposal(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.CodeWorkspaceRegistry") as registry:
            registry.return_value.create_candidate_from_patch_proposal.return_value = {
                "derivation_id": "deriv_h5", "test_status": "not_run",
            }
            response = self.client.post(
                "/api/bio/code-workspaces/codews_1/derivations",
                json={"patch_proposal": {
                    "base": {"library_id": "lib_1", "snapshot_id": "snap_1"},
                    "changes": [{"op": "add", "path": "a.py", "content": "x=1\n"}],
                }},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["derivation_id"], "deriv_h5")
        registry.return_value.create_candidate_from_patch_proposal.assert_called_once()

    def test_materialize_route_requires_human_and_returns_record(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("services.runtime.code_materializations.CodeMaterializationRegistry") as registry:
            registry.return_value.materialize.return_value = {
                "materialization_id": "mat_1",
                "status": "materialized",
            }
            response = self.client.post(
                "/api/bio/code-derivations/deriv_1/materialize",
                json={"source_root": "G:/repos/pkg"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["status"], "materialized")
        registry.return_value.materialize.assert_called_once()

    def test_materialize_route_rejects_non_human(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch(
                 "routes.bio.require_human_action",
                 side_effect=Forbidden("human required"),
             ), mock.patch(
                 "services.runtime.code_materializations.CodeMaterializationRegistry"
             ) as registry:
            response = self.client.post(
                "/api/bio/code-derivations/deriv_1/materialize",
                json={"source_root": "G:/repos/pkg"},
            )
        self.assertEqual(response.status_code, 403)
        registry.assert_not_called()

    def test_validation_and_harness_routes(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("services.runtime.code_materializations.CodeMaterializationRegistry") as registry:
            registry.return_value.validate.return_value = {
                "materialization_id": "mat_1",
                "status": "validated",
                "validation_status": "passed",
            }
            registry.return_value.record_harness.return_value = {
                "materialization_id": "mat_1",
                "harness": {"status": "passed"},
            }
            validated = self.client.post(
                "/api/bio/code-materializations/mat_1/validate",
                json={"timeout": 30},
            )
            harnessed = self.client.post(
                "/api/bio/code-materializations/mat_1/harness",
                json={},
            )
        self.assertEqual(validated.status_code, 200)
        self.assertEqual(validated.json["validation_status"], "passed")
        self.assertEqual(harnessed.status_code, 200)
        self.assertEqual(harnessed.json["harness"]["status"], "passed")

    def test_materialization_error_status_mapping(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("services.runtime.code_materializations.CodeMaterializationRegistry") as registry:
            registry.return_value.validate.side_effect = CodeMaterializationError(
                "validation must pass", "validation_not_passed"
            )
            response = self.client.post(
                "/api/bio/code-materializations/mat_1/validate", json={}
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["code"], "validation_not_passed")

    def test_materialization_list_and_detail(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("services.runtime.code_materializations.CodeMaterializationRegistry") as registry:
            registry.return_value.list_for_derivation.return_value = [
                {"materialization_id": "mat_1"}
            ]
            registry.return_value.get.return_value = {
                "materialization_id": "mat_1",
            }
            listed = self.client.get(
                "/api/bio/code-derivations/deriv_1/materializations"
            )
            detail = self.client.get("/api/bio/code-materializations/mat_1")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            listed.json["materializations"][0]["materialization_id"], "mat_1"
        )
        self.assertEqual(detail.status_code, 200)


if __name__ == "__main__":
    unittest.main()
