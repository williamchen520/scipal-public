"""Desktop shell URL and local desktop-token auth tests."""
from __future__ import annotations

import os
import unittest
import urllib.parse
from unittest import mock

from flask import Flask, jsonify, session

from api_server_factory import _install_auth_hook
from scripts.scipal_desktop import build_url


class DesktopShellTest(unittest.TestCase):
    def test_build_url_keeps_page_and_adds_token(self):
        url = build_url(
            "http://127.0.0.1:5000", "/package-workbench.html", "token",
        )
        parsed = urllib.parse.urlsplit(url)
        self.assertEqual(parsed.path, "/package-workbench.html")
        self.assertEqual(
            urllib.parse.parse_qs(parsed.query)["desktop_token"], ["token"],
        )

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
            self.assertEqual(client.get("/page?desktop_token=desktop-token").status_code, 200)
            response = client.get("/api/me")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["user_id"], "desktop-user")
            other = app.test_client()
            self.assertEqual(other.get("/api/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
