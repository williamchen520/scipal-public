"""B7: ToolRelease route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.tool_releases import ToolReleaseError
from werkzeug.exceptions import Forbidden


class ToolReleaseRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_release(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.create_from_derivation.return_value = {"tool_id": "t1"}
            response = self.client.post("/api/bio/tool-releases", json={"derivation_id": "deriv_1"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["tool_id"], "t1")

    def test_create_release_requires_human_action(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-releases", json={"derivation_id": "deriv_1"})
        self.assertEqual(response.status_code, 403)

    def test_create_passes_freeze_approval_id(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.create_from_derivation.return_value = {"tool_id": "t1"}
            response = self.client.post(
                "/api/bio/tool-releases",
                json={"derivation_id": "deriv_1", "approval_id": "appr_freeze"},
            )
        self.assertEqual(response.status_code, 201)
        registry.return_value.create_from_derivation.assert_called_once_with(
            "ws_1", "u1",
            {"derivation_id": "deriv_1", "approval_id": "appr_freeze"},
        )

    def test_approve_requires_human_action(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-releases/t1/1.0.0/approve")
        self.assertEqual(response.status_code, 403)

    def test_approve_success(self):
        self._session()
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.approve.return_value = {"tool_id": "t1", "release_status": "approved"}
            response = self.client.post("/api/bio/tool-releases/t1/1.0.0/approve")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["release_status"], "approved")

    def test_approve_legacy_routes_to_explicit_adoption(self):
        self._session()
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.get.return_value = {"release_status": "legacy"}
            registry.return_value.approve.side_effect = ToolReleaseError(
                "only draft tool releases can be approved", "not_draft",
            )
            registry.return_value.adopt_legacy.return_value = {
                "tool_id": "t1", "version": "1.0.0", "release_status": "approved",
            }
            response = self.client.post(
                "/api/bio/tool-releases/t1/1.0.0/approve",
                json={"approval_id": "appr_legacy"},
            )
        self.assertEqual(response.status_code, 200)
        registry.return_value.adopt_legacy.assert_called_once_with(
            "ws_1", "u1", "t1", "1.0.0",
            approval_id="appr_legacy", approval_scope="",
        )

    def test_approve_passes_approval_id(self):
        self._session()
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.approve.return_value = {"tool_id": "t1"}
            response = self.client.post(
                "/api/bio/tool-releases/t1/1.0.0/approve",
                json={"approval_id": "appr_1", "approval_scope": "release-1"},
            )
        self.assertEqual(response.status_code, 200)
        registry.return_value.approve.assert_called_once_with(
            "ws_1", "u1", "t1", "1.0.0",
            approval_id="appr_1", approval_scope="release-1",
        )

    def test_release_not_found(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolReleaseRegistry") as registry:
            registry.return_value.get.return_value = None
            response = self.client.get("/api/bio/tool-releases/t1/1.0.0")
        self.assertEqual(response.status_code, 404)

    def test_create_approval_requires_human_action(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/approvals", json={})
        self.assertEqual(response.status_code, 403)

    def test_create_approval(self):
        self._session()
        payload = {
            "action": "tool.release.approve",
            "target_type": "tool_release",
            "target_id": "scanpy.qc@1.0.0",
            "target_digest": "sha256:abc",
        }
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
            mock.patch("routes.bio.ApprovalRegistry") as registry:
            record = registry.return_value.create.return_value
            record.as_dict.return_value = {"approval_id": "appr_1"}
            response = self.client.post("/api/bio/approvals", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["approval_id"], "appr_1")
        registry.return_value.create.assert_called_once_with(
            "ws_1", "u1", "tool.release.approve",
            target_type="tool_release",
            target_id="scanpy.qc@1.0.0",
            target_digest="sha256:abc",
            scope="",
            ttl_seconds=86400,
            single_use=True,
        )

    def test_revoke_approval(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.ApprovalRegistry") as registry:
            record = registry.return_value.revoke.return_value
            record.as_dict.return_value = {"approval_id": "appr_1", "state": "revoked"}
            response = self.client.post(
                "/api/bio/approvals/appr_1/revoke",
                json={"reason": "cleanup"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["state"], "revoked")
        registry.return_value.revoke.assert_called_once_with(
            "appr_1", "u1", "cleanup", workspace_id="ws_1",
        )


if __name__ == "__main__":
    unittest.main()
