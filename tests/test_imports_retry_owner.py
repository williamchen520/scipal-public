"""Imports retry must check tenant before mutating (W1 1C)."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.imports import build_imports_blueprint


class ImportRetryOrderTest(unittest.TestCase):
    def setUp(self):
        os.environ["SCIPAL_AUTH_REQUIRED"] = "0"

    def test_retry_checks_tenant_before_mutation(self):
        app = Flask(__name__)
        app.register_blueprint(build_imports_blueprint())
        client = app.test_client()
        with mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"tenant_id": "other"},
        ), mock.patch("routes.imports.import_session.retry_items") as retry:
            self.assertEqual(client.post("/api/imports/i1/retry").status_code, 404)
            retry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
