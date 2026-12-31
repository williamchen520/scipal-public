"""P0 import auth error contract."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.imports import build_imports_blueprint


class ImportAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.register_blueprint(build_imports_blueprint())
        self.client = self.app.test_client()

    def test_401_has_actionable_hint(self) -> None:
        with mock.patch("routes.imports.auth_required", return_value=True):
            response = self.client.post("/api/imports/upload")
        self.assertEqual(response.status_code, 401)
        body = response.get_json()
        self.assertEqual(body["code"], "auth_required")
        self.assertIn("SCIPAL_INTERNAL_TOKEN", body["hint"])

    def test_legacy_local_entry_is_deprecated(self) -> None:
        from types import SimpleNamespace

        with mock.patch("routes.imports.auth_required", return_value=False), mock.patch(
            "routes.imports.context_from_env", return_value=SimpleNamespace(tenant_id="default")
        ), mock.patch(
            "routes.imports.save_local_paths", return_value={"import_id": "imp_1", "status": "queued"}
        ):
            response = self.client.post("/api/imports/local", json={"paths": ["/tmp/a.xml"], "library_id": "lib"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers.get("Deprecation"), "true")
        self.assertIn("/api/imports/upload", response.headers.get("Link", ""))

    def test_all_import_writes_require_auth_and_hint(self) -> None:
        endpoints = [
            ("POST", "/api/imports/upload"),
            ("POST", "/api/imports/local"),
            ("POST", "/api/imports"),
            ("POST", "/api/imports/i1/enqueue"),
            ("POST", "/api/imports/i1/process"),
            ("PATCH", "/api/imports/i1/items/item_0001/metadata"),
            ("POST", "/api/imports/i1/retry"),
        ]
        with mock.patch("routes.imports.auth_required", return_value=True), mock.patch(
            "routes.imports.current", return_value=None
        ):
            for method, path in endpoints:
                with self.subTest(method=method, path=path):
                    response = self.client.open(path, method=method, json={})
                    self.assertEqual(response.status_code, 401)
                    body = response.get_json()
                    self.assertEqual(body["code"], "auth_required")
                    self.assertIn("SCIPAL_INTERNAL_TOKEN", body["hint"])


if __name__ == "__main__":
    unittest.main()
