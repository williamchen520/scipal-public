"""P0-02/P0-04 regression tests: Bio control plane human gates and drafts.

Audit baseline: V-01 (member-registered tools ran via legacy) and V-03
(Bio control-plane writes had no human gate).  These tests exercise the real
``require_human_action`` / ``require_service_authorization`` checks instead of
mocking the gate away.
"""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from api_server_factory import _install_auth_hook
from routes.bio import build_bio_blueprint
from services.experiments import bio_runs
from services.security.principal import (
    Principal,
    bind_principal,
    from_api_token,
)
from services.runtime.tool_releases import ToolReleaseError, require_runnable_tool


class _FakeRegistry:
    def __init__(self, captured):
        self.captured = captured

    def register(self, workspace_id, spec, *, actor=""):
        self.captured["spec"] = spec
        self.captured["actor"] = actor
        return spec.to_dict()


def _tool_payload() -> dict:
    return {
        "tool_id": "audit.tool",
        "version": "1.0.0",
        "name": "audit tool",
        "engine_ref": "local:audit",
        "image_digest": "sha256:" + "a" * 64,
    }


class RegisterToolDraftTests(unittest.TestCase):
    def test_register_forces_draft_and_ignores_client_status(self):
        captured: dict = {}
        with mock.patch.object(
            bio_runs, "ToolRegistry", return_value=_FakeRegistry(captured)
        ):
            row = bio_runs.register_tool(
                "ws_1",
                "member_1",
                {**_tool_payload(), "status": "active", "release_status": "approved"},
            )
        self.assertEqual(captured["spec"].status, "draft")
        self.assertEqual(captured["spec"].release_status, "draft")
        self.assertEqual(row["release_status"], "draft")
        with self.assertRaises(ToolReleaseError) as ctx:
            require_runnable_tool(row)
        self.assertEqual(ctx.exception.code, "tool_release_not_approved")


class ApiTokenKindTests(unittest.TestCase):
    def test_from_api_token_never_returns_human_kind(self):
        principal = from_api_token({"user_id": "u1", "kind": "user"})
        self.assertIsNotNone(principal)
        self.assertEqual(principal.kind, "service")

    def test_api_tokens_cannot_configure_kind_user(self):
        app = Flask(__name__)
        app.secret_key = "test"
        env = {
            "SCIPAL_API_TOKEN": "",
            "SCIPAL_API_TOKENS": json.dumps(
                {"tok": {"user_id": "u1", "kind": "user"}}
            ),
            "SCIPAL_INTERNAL_TOKEN": "",
            "SCIPAL_DESKTOP_TOKEN": "",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with self.assertRaises(RuntimeError):
                _install_auth_hook(app)


class BioControlPlaneGateTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _agent_context(self):
        return bind_principal(
            Principal(user_id="agent_1", workspace_id="ws_1", kind="agent")
        )

    def _assert_agent_denied(self, path, payload=None):
        with mock.patch.dict(
            os.environ, {"SCIPAL_HUMAN_ACTION_TOKEN": "human-token"}, clear=False
        ), mock.patch(
            "services.security.human_action._audit_denial"
        ), mock.patch(
            "routes.bio.resolve_workspace", return_value="ws_1"
        ), self._agent_context():
            response = self.client.post(path, json=payload or {})
        self.assertEqual(response.status_code, 403, response.get_json())

    def test_tools_create_agent_denied(self):
        with mock.patch("routes.bio.register_tool") as register:
            self._assert_agent_denied("/api/bio/tools", _tool_payload())
        register.assert_not_called()

    def test_runs_create_agent_denied(self):
        with mock.patch("routes.bio.create_bio_run") as create:
            self._assert_agent_denied(
                "/api/bio/runs", {"tool_id": "audit.tool", "tool_version": "1.0.0"}
            )
        create.assert_not_called()

    def test_sites_create_agent_denied(self):
        with mock.patch("routes.bio.SiteRegistry") as registry:
            self._assert_agent_denied("/api/bio/sites", {"site_id": "site_1"})
        registry.assert_not_called()

    def test_schedule_agent_denied(self):
        with mock.patch("routes.bio.SiteRegistry") as registry:
            self._assert_agent_denied(
                "/api/bio/schedule", {"site_policy": "require"}
            )
        registry.assert_not_called()

    def test_runner_token_agent_denied(self):
        with mock.patch("routes.bio.SiteRegistry") as registry:
            self._assert_agent_denied("/api/bio/sites/site_1/runner-token")
        registry.assert_not_called()

    def test_runner_token_requires_manage_workspace(self):
        with mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False
        ), mock.patch("routes.bio.require_human_action"), mock.patch(
            "routes.bio.resolve_workspace", return_value="ws_1"
        ), mock.patch("routes.bio.SiteRegistry") as sites, mock.patch(
            "routes.bio.SiteJobRegistry"
        ) as jobs, bind_principal(
            Principal(
                user_id="u1",
                workspace_id="ws_1",
                roles=("member",),
                kind="user",
            )
        ):
            sites.return_value.get_site.return_value = {"site_id": "site_1"}
            response = self.client.post("/api/bio/sites/site_1/runner-token")
        self.assertEqual(response.status_code, 403)
        jobs.return_value.issue_token.assert_not_called()

    def test_runner_token_owner_allowed(self):
        with mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False
        ), mock.patch("routes.bio.require_human_action"), mock.patch(
            "routes.bio.resolve_workspace", return_value="ws_1"
        ), mock.patch("routes.bio.SiteRegistry") as sites, mock.patch(
            "routes.bio.SiteJobRegistry"
        ) as jobs, bind_principal(
            Principal(
                user_id="u1",
                workspace_id="ws_1",
                roles=("owner",),
                kind="user",
            )
        ):
            sites.return_value.get_site.return_value = {"site_id": "site_1"}
            jobs.return_value.issue_token.return_value = {
                "site_id": "site_1",
                "token": "srt_x",
            }
            response = self.client.post("/api/bio/sites/site_1/runner-token")
        self.assertEqual(response.status_code, 201, response.get_json())

    def test_human_action_gate_is_invoked_before_writes(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"
        with mock.patch(
            "routes.bio.require_human_action",
            side_effect=Forbidden("human confirmation required"),
        ), mock.patch(
            "routes.bio.resolve_workspace", return_value="ws_1"
        ), mock.patch("routes.bio.register_tool") as register:
            response = self.client.post("/api/bio/tools", json=_tool_payload())
        self.assertEqual(response.status_code, 403)
        register.assert_not_called()


if __name__ == "__main__":
    unittest.main()
