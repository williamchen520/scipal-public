"""PDF auth regression: no token, bad token, valid signed URL."""
from __future__ import annotations

import os
import unittest

from flask import Flask, jsonify

from api_server_factory import _install_auth_hook
from services.security.signed_url import sign_path


class PdfAuthGateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.previous = {
            "SCIPAL_SECRET_KEY": os.environ.get("SCIPAL_SECRET_KEY"),
            "SCIPAL_URL_SECRET": os.environ.get("SCIPAL_URL_SECRET"),
        }
        os.environ["SCIPAL_SECRET_KEY"] = "test-secret-key-with-32-bytes-minimum"
        os.environ["SCIPAL_URL_SECRET"] = "test-url-secret"
        app = Flask(__name__)
        _install_auth_hook(app)

        @app.get("/api/artifacts/<artifact_id>/pdf")
        def _pdf(artifact_id: str):
            return jsonify({"ok": True, "artifact_id": artifact_id})

        self.client = app.test_client()

    def tearDown(self) -> None:
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_no_credentials_is_401(self) -> None:
        self.assertEqual(self.client.get("/api/artifacts/a1/pdf").status_code, 401)

    def test_invalid_token_is_403(self) -> None:
        response = self.client.get("/api/artifacts/a1/pdf?token=bad&expires=9999999999")
        self.assertEqual(response.status_code, 403)

    def test_valid_signed_url_passes(self) -> None:
        path = "/api/artifacts/a1/pdf"
        signed = sign_path(path, 60)
        response = self.client.get(signed)
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
