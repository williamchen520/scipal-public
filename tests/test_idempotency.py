"""Idempotency-Key: proposal draft replay tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.proposals import build_proposals_blueprint
from services.db.idempotency import request_hash


class RequestHashTests(unittest.TestCase):
    def test_stable_and_sensitive(self) -> None:
        self.assertEqual(request_hash({"a": 1, "b": 2}), request_hash({"b": 2, "a": 1}))
        self.assertNotEqual(request_hash({"a": 1}), request_hash({"a": 2}))


class DraftIdempotencyRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_proposals_blueprint())
        self.client = app.test_client()

    def test_replay_returns_stored_response(self) -> None:
        stored = {"ok": True, "draft": {"draft_id": "d1", "state": "editing"}}
        with mock.patch("routes.proposals.require_human_action"), \
             mock.patch("services.db.idempotency.begin", return_value=stored), \
             mock.patch("services.proposals.drafts.create_draft") as create:
            response = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": "c", "title": "t", "claim_text": "x"},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["draft"]["draft_id"], "d1")
        create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
