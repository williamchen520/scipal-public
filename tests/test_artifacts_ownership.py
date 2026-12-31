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

    def test_create_artifact_requires_content_and_creates_draft(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        with mock.patch("routes.artifacts.require_human_action"), \
             mock.patch(
                 "routes.artifacts.create_manifest",
                 return_value={"artifact_id": "a1", "state": "draft"},
             ) as created, \
             mock.patch("routes.artifacts.put_payload") as put, \
             mock.patch(
                 "routes.artifacts.set_storage_ref",
                 return_value={"artifact_id": "a1", "state": "draft"},
             ), \
             mock.patch("routes.artifacts.append_event") as event:
            missing = client.post("/api/artifacts", json={})
            self.assertEqual(missing.status_code, 400)
            created.assert_not_called()
            response = client.post(
                "/api/artifacts", json={"content": "x = 1", "artifact_class": "other"}
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["artifact"]["artifact_id"], "a1")
        put.assert_called_once()
        event.assert_called_once()

    def test_set_scope_binds_approval(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {
            "artifact_id": "a1",
            "owner_id": "alice",
            "workspace_id": "ws1",
            "content_hash": "sha256:abc",
        }
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.require_human_approval") as approved, \
             mock.patch(
                 "routes.artifacts.set_scope",
                 return_value={**row, "scope": "formal"},
             ):
            response = client.post(
                "/api/artifacts/a1/scope", json={"scope": "formal"}
            )
        self.assertEqual(response.status_code, 200)
        approved.assert_called_once()
        kwargs = approved.call_args.kwargs
        self.assertEqual(kwargs["action"], "artifact.scope")
        self.assertEqual(kwargs["target_id"], "a1")
        self.assertEqual(kwargs["target_digest"], "sha256:abc")
        self.assertEqual(kwargs["scope"], "formal")

    def test_release_approves_with_human_action(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {
            "artifact_id": "a1",
            "owner_id": "alice",
            "workspace_id": "ws1",
            "content_hash": "sha256:abc",
        }
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.require_human_action") as gate, \
             mock.patch(
                 "services.artifacts.release.approve_release",
                 return_value={"release_id": "rel_1"},
             ) as approve:
            response = client.post(
                "/api/artifacts/a1/release",
                json={"target": "external", "note": "ok"},
            )
        self.assertEqual(response.status_code, 201)
        gate.assert_called_once()
        self.assertEqual(approve.call_args.kwargs["target"], "external")
        self.assertEqual(approve.call_args.kwargs["note"], "ok")

    def test_release_maps_gate_failure_to_409(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {
            "artifact_id": "a1",
            "owner_id": "alice",
            "workspace_id": "ws1",
            "content_hash": "sha256:abc",
        }
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.require_human_action"), \
             mock.patch(
                 "services.artifacts.release.approve_release",
                 side_effect=ValueError("publication gate not satisfied"),
             ):
            response = client.post("/api/artifacts/a1/release", json={})
        self.assertEqual(response.status_code, 409)

    def test_revision_create_and_restore(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {
            "artifact_id": "a1",
            "owner_id": "alice",
            "workspace_id": "ws1",
            "content_hash": "sha256:abc",
        }
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.require_human_action"), \
             mock.patch("routes.artifacts.list_revisions", return_value=[]), \
             mock.patch("routes.artifacts.put_revision", return_value={"sha256": "h1", "size_bytes": 3}), \
             mock.patch("routes.artifacts.add_revision", return_value={"revision": 1}) as added, \
             mock.patch("routes.artifacts.append_event"):
            missing = client.post("/api/artifacts/a1/revisions", json={})
            self.assertEqual(missing.status_code, 400)
            created = client.post(
                "/api/artifacts/a1/revisions", json={"content": "abc"}
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(added.call_args.args[1], 1)
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.get_revision", return_value={"content": "old"}), \
             mock.patch("routes.artifacts.require_human_action"), \
             mock.patch("routes.artifacts.replace_payload", return_value={"sha256": "h2"}), \
             mock.patch("routes.artifacts.set_content_hash", return_value={**row, "content_hash": "h2"}), \
             mock.patch("routes.artifacts.append_event"):
            restored = client.post("/api/artifacts/a1/revisions/1/restore")
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.get_json()["restored_revision"], 1)

    def test_restore_missing_revision_returns_404(self):
        client = self._app(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        row = {
            "artifact_id": "a1",
            "owner_id": "alice",
            "workspace_id": "ws1",
            "content_hash": "sha256:abc",
        }
        with mock.patch("routes.artifacts.get_manifest", return_value=row), \
             mock.patch("routes.artifacts.get_revision", return_value=None), \
             mock.patch("routes.artifacts.require_human_action"):
            response = client.post("/api/artifacts/a1/revisions/99/restore")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
