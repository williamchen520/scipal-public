"""CSRF double-submit contract for cookie sessions."""

import os
import unittest
from unittest import mock

from flask import Flask, session

from services.security import csrf


class CsrfTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.secret_key = "test"

    def _check(self, method, headers=None, cookie=None, user="alice"):
        headers = headers or {}
        if cookie:
            headers["Cookie"] = f"{csrf.COOKIE}={cookie}"
        with self.app.test_request_context("/api/papers/x", method=method, headers=headers):
            if user:
                session["user_id"] = user
            return csrf.check()

    def test_required_by_default(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_CSRF_REQUIRED", None)
            result = self._check("POST", cookie="abc")
        self.assertEqual(result[1], 403)

    def test_explicit_zero_disables(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CSRF_REQUIRED": "0"}):
            self.assertIsNone(self._check("POST"))

    def test_required_blocks_missing_token(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CSRF_REQUIRED": "1"}):
            result = self._check("POST", cookie="abc")
        self.assertEqual(result[1], 403)

    def test_required_accepts_matching_token(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CSRF_REQUIRED": "1"}):
            self.assertIsNone(self._check("POST", headers={csrf.HEADER: "abc"}, cookie="abc"))

    def test_bearer_is_exempt(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CSRF_REQUIRED": "1"}):
            self.assertIsNone(self._check("POST", headers={"Authorization": "Bearer x"}))

    def test_install_requires_token_for_cookie_session(self) -> None:
        app = Flask(__name__)
        app.secret_key = "test"

        @app.route("/api/echo", methods=["GET", "POST"])
        def echo():
            return {"ok": True}

        csrf.install(app)
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = "alice"
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_CSRF_REQUIRED", None)
            missing = client.post("/api/echo")
            issued = client.get("/api/echo")
            token = client.get_cookie(csrf.COOKIE)
            accepted = client.post("/api/echo", headers={csrf.HEADER: token.value})
        self.assertEqual(missing.status_code, 403)
        self.assertEqual(issued.status_code, 200)
        self.assertIsNotNone(token)
        self.assertEqual(accepted.status_code, 200)


if __name__ == "__main__":
    unittest.main()
