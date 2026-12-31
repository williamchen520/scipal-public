"""M-2: desktop session bootstrap without long-lived tokens in URLs."""

from __future__ import annotations

import os
import time
import unittest
from unittest import mock

from flask import Flask, jsonify, session

import api_server_factory as factory


class DesktopSessionExchangeTests(unittest.TestCase):
    def setUp(self) -> None:
        factory._DESKTOP_CODES.clear()
        self.env = mock.patch.dict(
            os.environ,
            {
                "SCIPAL_DESKTOP_TOKEN": "desktop-token",
                "SCIPAL_DESKTOP_USER_ID": "desktop-user",
                "SCIPAL_DESKTOP_WORKSPACE_ID": "ws1",
                "SCIPAL_API_TOKEN": "",
                "SCIPAL_API_TOKENS": "",
            },
            clear=False,
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(factory._DESKTOP_CODES.clear)
        app = Flask(__name__)
        app.secret_key = "test-secret"
        factory._install_auth_hook(app)

        @app.get("/page")
        def page():
            return "ok"

        @app.get("/api/me")
        def me():
            return jsonify(
                {
                    "user_id": session.get("user_id"),
                    "workspace_id": session.get("workspace_id"),
                }
            )

        self.app = app

    def test_one_time_code_sets_session_and_removes_query(self) -> None:
        code = factory.create_desktop_exchange_code()
        client = self.app.test_client()
        response = client.get(f"/page?keep=1&desktop_code={code}")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/page?keep=1")
        body = client.get("/api/me").get_json()
        self.assertEqual(body, {"user_id": "desktop-user", "workspace_id": "ws1"})

    def test_code_is_single_use(self) -> None:
        code = factory.create_desktop_exchange_code()
        first = self.app.test_client()
        self.assertEqual(first.get(f"/page?desktop_code={code}").status_code, 302)
        second = self.app.test_client()
        self.assertEqual(second.get(f"/page?desktop_code={code}").status_code, 401)
        self.assertEqual(second.get("/api/me").status_code, 401)

    def test_expired_code_is_rejected(self) -> None:
        code = factory.create_desktop_exchange_code()
        factory._DESKTOP_CODES[code] = (time.time() - 1, "desktop-token")
        response = self.app.test_client().get(f"/page?desktop_code={code}")
        self.assertEqual(response.status_code, 401)

    def test_long_lived_token_in_query_is_rejected(self) -> None:
        client = self.app.test_client()
        response = client.get("/page?desktop_token=desktop-token")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(client.get("/api/me").status_code, 401)

    def test_post_body_session_channel(self) -> None:
        client = self.app.test_client()
        self.assertEqual(
            client.post("/api/desktop/session", json={"token": "wrong"}).status_code,
            401,
        )
        self.assertEqual(
            client.post("/api/desktop/session", json={}).status_code, 401
        )
        self.assertEqual(
            client.post(
                "/api/desktop/session", json={"token": "desktop-token"}
            ).status_code,
            200,
        )
        self.assertEqual(client.get("/api/me").get_json()["user_id"], "desktop-user")

    def test_code_issue_requires_configured_desktop_token(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_DESKTOP_TOKEN": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                factory.create_desktop_exchange_code()


if __name__ == "__main__":
    unittest.main()
