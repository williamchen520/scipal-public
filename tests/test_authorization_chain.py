"""B1 authorization chain: desktop/internal tokens, target workspace, stale roles."""

from __future__ import annotations

import os
import unittest
import uuid
from pathlib import Path
from unittest import mock

from flask import Blueprint, Flask, jsonify, session

from api_server_factory import AppConfig, _install_auth_hook, create_app
from routes.tenancy import build_tenancy_blueprint
from services.security import csrf
from services.security.enforcement import install_authorization_hook
from services.security.human_action import require_human_action
from services.security.principal import current
from services.security.route_authorization import authorize_route
from tests.support import tenancy_memory as tenancy


def _unique(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _user(prefix: str = "u") -> str:
    username = _unique(prefix)
    return tenancy.create_user(username, "long-enough-password")["user_id"]


def _workspace(owner_id: str, prefix: str = "ws") -> str:
    workspace_id = _unique(prefix)
    tenancy.create_workspace("B1 workspace", owner_id, workspace_id=workspace_id)
    return workspace_id


def _register_b1_routes(app: Flask) -> None:
    bp = Blueprint("b1_test", __name__)

    @bp.get("/page")
    def page():
        return "ok"

    @bp.post("/api/b1/write")
    @authorize_route("write", "notes")
    def b1_write():
        principal = current()
        return jsonify(
            {
                "ok": True,
                "workspace": principal.workspace_id if principal else None,
                "roles": list(principal.roles) if principal else [],
            }
        )

    @bp.post("/api/b1/formal")
    @authorize_route("write", "notes")
    def b1_formal():
        require_human_action()
        return jsonify({"ok": True})

    app.register_blueprint(bp)


def _app(*, tenancy_routes: bool = False) -> Flask:
    app = Flask("b1_auth_chain_test")
    app.secret_key = "test-secret"
    if tenancy_routes:
        app.register_blueprint(build_tenancy_blueprint(db_path="unused"))
    _register_b1_routes(app)
    _install_auth_hook(app)
    install_authorization_hook(app)
    return app


class AuthorizationChainTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = mock.patch.dict(os.environ, {
            "SCIPAL_AUTH_REQUIRED": "1",
            "SCIPAL_API_TOKEN": "",
            "SCIPAL_API_TOKENS": "",
            "SCIPAL_DESKTOP_BOOTSTRAP_OWNER": "",
            "SCIPAL_INTERNAL_TOKEN": "",
            "SCIPAL_INTERNAL_USER_ID": "",
            "SCIPAL_INTERNAL_WORKSPACE_ID": "",
            "SCIPAL_HUMAN_ACTION_TOKEN": "",
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_desktop_token_resolves_membership_for_writes(self) -> None:
        user_id = _user("desktop")
        workspace_id = _workspace(user_id)
        with mock.patch.dict(os.environ, {
            "SCIPAL_DESKTOP_TOKEN": "desktop-token",
            "SCIPAL_DESKTOP_USER_ID": user_id,
            "SCIPAL_DESKTOP_WORKSPACE_ID": workspace_id,
        }, clear=False):
            app = _app()
            client = app.test_client()
            self.assertEqual(
                client.post(
                    "/api/desktop/session", json={"token": "desktop-token"}
                ).status_code,
                200,
            )
            with client.session_transaction() as sess:
                self.assertNotIn("roles", sess)
            response = client.post("/api/b1/write")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["workspace"], workspace_id)
        self.assertEqual(payload["roles"], ["owner"])

    def test_desktop_owner_bootstrap_is_explicit_and_only_default_workspace(self) -> None:
        tenancy.bootstrap_default_workspace()
        user_id = _user("desktop_bootstrap")
        self.assertIsNone(tenancy.get_membership("ws_default", user_id))

        env = {
            "SCIPAL_DESKTOP_TOKEN": "desktop-token",
            "SCIPAL_DESKTOP_USER_ID": user_id,
            "SCIPAL_DESKTOP_WORKSPACE_ID": "ws_default",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            client = _app().test_client()
            client.post("/api/desktop/session", json={"token": "desktop-token"})
            denied = client.post("/api/b1/write")
        self.assertEqual(denied.status_code, 403)
        self.assertIsNone(tenancy.get_membership("ws_default", user_id))

        with mock.patch.dict(os.environ, {**env, "SCIPAL_DESKTOP_BOOTSTRAP_OWNER": "1"}, clear=False):
            client = _app().test_client()
            client.post("/api/desktop/session", json={"token": "desktop-token"})
            membership = tenancy.get_membership("ws_default", user_id)
            self.assertIsNotNone(membership)
            self.assertEqual(membership.role, "owner")
            allowed = client.post("/api/b1/write")
        self.assertEqual(allowed.status_code, 200)

    def test_internal_agent_membership_does_not_satisfy_human_gate(self) -> None:
        user_id = _user("internal")
        workspace_id = _workspace(user_id)
        env = {
            "SCIPAL_INTERNAL_TOKEN": "internal-token",
            "SCIPAL_INTERNAL_USER_ID": user_id,
            "SCIPAL_INTERNAL_WORKSPACE_ID": workspace_id,
            "SCIPAL_HUMAN_ACTION_TOKEN": "human-token",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.security.human_action._audit_denial"
        ):
            client = _app().test_client()
            headers = {"X-SCIPAL-Internal-Token": "internal-token"}
            write = client.post("/api/b1/write", headers=headers)
            formal = client.post("/api/b1/formal", headers=headers)
        self.assertEqual(write.status_code, 200)
        self.assertEqual(write.get_json()["roles"], ["owner"])
        self.assertEqual(formal.status_code, 403)
        self.assertIn("human confirmation required", formal.get_data(as_text=True))

    def test_header_target_workspace_uses_target_membership(self) -> None:
        user_id = _user("cross")
        workspace_a = _workspace(user_id, "ws_a")
        owner_b = _user("owner_b")
        workspace_b = _workspace(owner_b, "ws_b")
        tenancy.add_member(workspace_b, user_id, "viewer")

        client = _app().test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["workspace_id"] = workspace_a
        allowed = client.post("/api/b1/write")
        denied = client.post(
            "/api/b1/write",
            headers={"X-SciPal-Workspace": workspace_b},
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(denied.status_code, 403)

    def test_demoted_membership_overrides_stale_session_roles(self) -> None:
        user_id = _user("stale")
        workspace_id = _workspace(user_id)
        app = _app()
        client = app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["workspace_id"] = workspace_id
            sess["roles"] = ["owner"]
        before = client.post("/api/b1/write")
        tenancy.add_member(workspace_id, user_id, "viewer")
        after = client.post("/api/b1/write")
        self.assertEqual(before.status_code, 200)
        self.assertEqual(after.status_code, 403)

    def test_switch_to_readable_workspace_allows_read_but_blocks_write(self) -> None:
        user_id = _user("switch")
        workspace_a = _workspace(user_id, "ws_a")
        owner_b = _user("switch_b")
        workspace_b = _workspace(owner_b, "ws_b")
        tenancy.add_member(workspace_b, user_id, "viewer")

        with mock.patch.dict(os.environ, {
            "SCIPAL_DESKTOP_TOKEN": "",
            "SCIPAL_API_TOKEN": "",
            "SCIPAL_API_TOKENS": "",
        }, clear=False):
            client = _app(tenancy_routes=True).test_client()
            login = client.post(
                "/api/auth/login",
                json={"username": tenancy.get_user(user_id)["username"],
                      "password": "long-enough-password"},
            )
            self.assertEqual(login.status_code, 200)
            before = client.post("/api/b1/write")
            switched = client.post("/api/auth/workspace", json={"workspace_id": workspace_b})
            after = client.post("/api/b1/write")
        self.assertEqual(before.status_code, 200)
        self.assertEqual(switched.status_code, 200)
        self.assertEqual(switched.get_json()["workspace_id"], workspace_b)
        self.assertEqual(after.status_code, 403)
        with client.session_transaction() as sess:
            self.assertEqual(sess.get("workspace_id"), workspace_b)
            self.assertNotIn("roles", sess)


class RealAppFactoryGoldenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = mock.patch.dict(
            os.environ,
            {
                "SCIPAL_AUTH_REQUIRED": "1",
                "SCIPAL_CSRF_REQUIRED": "1",
                "SCIPAL_API_TOKEN": "",
                "SCIPAL_API_TOKENS": "",
                "SCIPAL_DESKTOP_TOKEN": "",
                "SCIPAL_DESKTOP_USER_ID": "",
                "SCIPAL_DESKTOP_WORKSPACE_ID": "",
                "SCIPAL_DESKTOP_BOOTSTRAP_OWNER": "",
                "SCIPAL_INTERNAL_TOKEN": "",
                "SCIPAL_INTERNAL_USER_ID": "",
                "SCIPAL_INTERNAL_WORKSPACE_ID": "",
                "SCIPAL_HUMAN_ACTION_TOKEN": "",
            },
            clear=False,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_create_app_workspace_switch_denies_write(self) -> None:
        user_id = _user("real_app")
        username = tenancy.get_user(user_id)["username"]
        workspace_a = _workspace(user_id, "ws_a")
        workspace_b = _workspace(_user("real_app_b"), "ws_b")
        tenancy.add_member(workspace_b, user_id, "viewer")

        with mock.patch("api_server_factory.DB_PATH", Path("unused")):
            app = create_app(
                AppConfig(
                    strict_env=False,
                    bootstrap_tenancy=False,
                    load_plugins=False,
                )
            )
        client = app.test_client()
        login = client.post(
            "/api/auth/login",
            json={"username": username, "password": "long-enough-password"},
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get("/api/health").status_code, 200)
        token = client.get_cookie(csrf.COOKIE)
        self.assertIsNotNone(token)

        with mock.patch(
            "services.notes.service.create_note",
            return_value={
                "id": "note_1",
                "content": "golden",
                "workspace_id": workspace_a,
                "user_id": user_id,
            },
        ) as create_note:
            created = client.post(
                "/api/notes",
                headers={csrf.HEADER: token.value},
                json={"content": "golden"},
            )
            switched = client.post(
                "/api/auth/workspace",
                headers={csrf.HEADER: token.value},
                json={"workspace_id": workspace_b},
            )
            denied = client.post(
                "/api/notes",
                headers={csrf.HEADER: token.value},
                json={"content": "blocked"},
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(switched.status_code, 200)
        self.assertEqual(switched.get_json()["workspace_id"], workspace_b)
        self.assertEqual(denied.status_code, 403)
        self.assertIn("authorization denied", denied.get_data(as_text=True))
        self.assertEqual(create_note.call_count, 1)


if __name__ == "__main__":
    unittest.main()
