"""Desktop shell URL and local desktop-token auth tests."""
from __future__ import annotations

import os
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from flask import Flask, jsonify, session

from api_server_factory import _install_auth_hook, _install_static_routes
from scripts.scipal_desktop import (
    build_url,
    desktop_identity,
    desktop_page,
    remote_target,
    resolve_surface,
)


class DesktopShellTest(unittest.TestCase):
    def test_build_url_keeps_page_and_adds_one_time_code(self):
        url = build_url(
            "http://127.0.0.1:5000", "/package-workbench.html", "token",
        )
        parsed = urllib.parse.urlsplit(url)
        self.assertEqual(parsed.path, "/package-workbench.html")
        self.assertEqual(
            urllib.parse.parse_qs(parsed.query)["desktop_code"], ["token"],
        )
        self.assertNotIn("desktop_token", parsed.query)

    def test_desktop_page_defaults_to_web_spa_when_requested(self):
        self.assertEqual(desktop_page("", False), "/package-workbench.html")
        self.assertEqual(desktop_page("", True), "/")
        self.assertEqual(desktop_page("/papers", True), "/papers")

    def test_desktop_surface_prefers_built_vue_and_keeps_legacy_override(self):
        self.assertEqual(resolve_surface("", False, False, True), ("/", True))
        self.assertEqual(
            resolve_surface("", False, False, False),
            ("/package-workbench.html", False),
        )
        self.assertEqual(
            resolve_surface("", False, True, True),
            ("/package-workbench.html", False),
        )
        self.assertEqual(resolve_surface("", True, False, False), ("/", True))
        self.assertEqual(resolve_surface("/papers", False, False, True), ("/papers", False))
        with self.assertRaises(ValueError):
            resolve_surface("", True, True, True)

    def test_remote_target_requires_http_host(self):
        self.assertEqual(remote_target("https://scipal.example"), "https://scipal.example")
        with self.assertRaises(ValueError):
            remote_target("file:///tmp/index.html")

    def test_desktop_identity_prefers_configured_user_and_workspace(self):
        self.assertEqual(
            desktop_identity("alice", "ws_team"),
            ("alice", "ws_team"),
        )

    def test_desktop_identity_uses_default_workspace_owner(self):
        with mock.patch(
            "services.tenancy.bootstrap_default_workspace",
            return_value={"owner_user_id": "owner_1", "workspace_id": "ws_default"},
        ):
            self.assertEqual(desktop_identity(), ("owner_1", "ws_default"))

    def test_desktop_identity_falls_back_when_tenancy_unavailable(self):
        with mock.patch(
            "services.tenancy.bootstrap_default_workspace",
            side_effect=RuntimeError("postgres unavailable"),
        ):
            self.assertEqual(desktop_identity(), ("user_local", "ws_default"))

    def test_spa_fallback_serves_index_for_unknown_non_api_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<html>spa</html>", encoding="utf-8")
            app = Flask(__name__)
            app.static_folder = str(root)
            app.config["SCIPAL_SPA_FALLBACK"] = True
            _install_static_routes(app)
            client = app.test_client()
            response = client.get("/papers")
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn("spa", response.get_data(as_text=True))
            finally:
                response.close()
            self.assertEqual(client.get("/api/not-real").status_code, 404)

    def test_desktop_token_establishes_session_for_api(self):
        with mock.patch.dict(os.environ, {
            "SCIPAL_DESKTOP_TOKEN": "desktop-token",
            "SCIPAL_DESKTOP_USER_ID": "desktop-user",
            "SCIPAL_API_TOKEN": "",
            "SCIPAL_API_TOKENS": "",
        }):
            app = Flask(__name__)
            app.secret_key = "test-secret"
            _install_auth_hook(app)

            @app.get("/page")
            def page():
                return "ok"

            @app.get("/api/me")
            def me():
                return jsonify({"user_id": session.get("user_id")})

            client = app.test_client()
            self.assertEqual(
                client.post(
                    "/api/desktop/session", json={"token": "desktop-token"}
                ).status_code,
                200,
            )
            response = client.get("/api/me")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["user_id"], "desktop-user")
            other = app.test_client()
            self.assertEqual(other.get("/api/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
