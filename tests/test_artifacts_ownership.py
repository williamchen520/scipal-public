"""Artifact object ownership (W1 1B)."""
from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
