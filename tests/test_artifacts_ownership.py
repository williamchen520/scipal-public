"""Artifact object ownership (W1 1B)."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.artifacts import build_artifacts_blueprint
from services.security.principal import Principal, set_current


class ArtifactOwnershipTest(unittest.TestCase):
    def _app(self, principal):
        app = Flask(__name__)
        app.register_blueprint(build_artifacts_blueprint())

        @app.before_request
        def _principal():
            set_current(principal)

        return app.test_client()

    def test_other_workspace_is_404(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {"artifact_id": "a1", "owner_id": "bob", "workspace_id": "ws2"}
        with mock.patch("routes.artifacts.get_manifest", return_value=row):
            self.assertEqual(client.get("/api/artifacts/a1").status_code, 404)

    def test_same_owner_is_200(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {"artifact_id": "a1", "owner_id": "alice", "workspace_id": "ws1"}
        with mock.patch("routes.artifacts.get_manifest", return_value=row):
            response = client.get("/api/artifacts/a1")
            self.assertEqual(response.status_code, 200)

    def test_list_filters_principal_owner(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        with mock.patch("routes.artifacts.list_manifests", return_value=[]) as listed:
            self.assertEqual(client.get("/api/artifacts?owner=bob").status_code, 200)
            self.assertEqual(listed.call_args.kwargs["owner_id"], "alice")
            self.assertEqual(listed.call_args.kwargs["workspace_id"], "ws1")

    def test_promote_requires_bound_approval_in_auth_required_mode(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {"artifact_id": "a1", "owner_id": "alice", "workspace_id": "ws1", "content_hash": "sha256:abc"}
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), \
             mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("services.security.human_action._audit_denial"):
            response = client.post("/api/artifacts/a1/promote", json={"storage_mode": "classified"})
        self.assertEqual(response.status_code, 403)

    def test_promote_passes_bound_target_to_approval_helper(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {"artifact_id": "a1", "owner_id": "alice", "workspace_id": "ws1", "content_hash": "sha256:abc"}
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), \
             mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.require_human_approval") as approved, \
             mock.patch("routes.artifacts.promote", return_value={**row, "state": "accepted"}):
            response = client.post("/api/artifacts/a1/promote", json={"storage_mode": "classified"})
        self.assertEqual(response.status_code, 200)
        approved.assert_called_once()
        kwargs = approved.call_args.kwargs
        self.assertEqual(kwargs["action"], "artifact.promote")
        self.assertEqual(kwargs["target_type"], "artifact")
        self.assertEqual(kwargs["target_id"], "a1")
        self.assertEqual(kwargs["target_digest"], "sha256:abc")
        self.assertEqual(kwargs["scope"], "classified")


if __name__ == "__main__":
    unittest.main()
