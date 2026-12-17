"""Operation read-only API route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint


class BioOperationRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_operations_requires_auth(self):
        self.assertEqual(self.client.get("/api/bio/operations").status_code, 401)

    def test_list_operations(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.list.return_value = [{"operation_id": "op_1"}]
            response = self.client.get(
                "/api/bio/operations?status=committed&task_id=task_1&limit=2"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["operations"][0]["operation_id"], "op_1")
        registry.return_value.list.assert_called_once_with(
            "ws_1", status="committed", task_id="task_1", limit=2,
        )

    def test_invalid_limit(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"):
            response = self.client.get("/api/bio/operations?limit=nope")
        self.assertEqual(response.status_code, 400)

    def test_operation_detail(self):
        self._session()
        detail = {
            "operation": {"operation_id": "op_1"},
            "attempts": [{"attempt": 1}],
            "receipts": [{"receipt_id": "rcpt_1"}],
        }
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.get_detail.return_value = detail
            response = self.client.get("/api/bio/operations/op_1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["operation"]["operation_id"], "op_1")
        registry.return_value.get_detail.assert_called_once_with("ws_1", "op_1")

    def test_operation_detail_not_found(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.get_detail.return_value = None
            response = self.client.get("/api/bio/operations/missing")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
