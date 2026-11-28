"""P1.3 metadata correction route test."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from flask import Flask

from routes.imports import build_imports_blueprint


class MetadataRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_imports_blueprint())
        self.client = self.app.test_client()

    def test_patch_metadata_returns_import(self) -> None:
        with mock.patch("routes.imports.context_from_env", return_value=SimpleNamespace(tenant_id="default")), mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.import_session.update_item_metadata",
            return_value={"import_id": "imp_1", "items": []},
        ) as update:
            with self.client.session_transaction() as sess:
                sess["user_id"] = "user_1"
            response = self.client.patch(
                "/api/imports/imp_1/items/item_0001/metadata",
                json={"doi": "10.1/x", "year": 2025},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["import_id"], "imp_1")
        update.assert_called_once()

    def test_unknown_field_is_400(self) -> None:
        from services.imports.session import ImportSessionError

        with mock.patch("routes.imports.context_from_env", return_value=SimpleNamespace(tenant_id="default")), mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.import_session.update_item_metadata",
            side_effect=ImportSessionError("unsupported metadata field: password"),
        ):
            with self.client.session_transaction() as sess:
                sess["user_id"] = "user_1"
            response = self.client.patch(
                "/api/imports/imp_1/items/item_0001/metadata",
                json={"password": "x"},
            )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
