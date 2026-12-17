"""Operation read-only API route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.operations import OperationError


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

    def test_retry_requires_human(self):
        self._session()
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/operations/op_1/retry")
        self.assertEqual(response.status_code, 403)

    def test_retry_operation(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.retry.return_value = {
                "operation_id": "op_1", "status": "requested",
            }
            response = self.client.post("/api/bio/operations/op_1/retry")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["operation"]["status"], "requested")

    def test_retry_conflict(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.retry.side_effect = OperationError(
                "cannot retry", "retry_not_allowed",
            )
            response = self.client.post("/api/bio/operations/op_1/retry")
        self.assertEqual(response.status_code, 409)

    def test_cancel_operation(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.cancel.return_value = {
                "operation_id": "op_1", "status": "cancelled",
            }
            response = self.client.post("/api/bio/operations/op_1/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["operation"]["status"], "cancelled")

    def test_cancel_not_possible(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.OperationRegistry") as registry:
            registry.return_value.cancel.side_effect = OperationError(
                "cannot cancel", "cancel_not_possible",
            )
            response = self.client.post("/api/bio/operations/op_1/cancel")
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
