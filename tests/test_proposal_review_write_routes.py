"""Proposal review write route contracts."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.proposals import build_proposals_blueprint
from services.security.principal import Principal, set_current


class ProposalReviewWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_proposals_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        self.client = app.test_client()

    def test_create_draft_success_and_replay(self) -> None:
        draft = {"draft_id": "d1", "state": "editing"}
        with mock.patch(
            "services.db.idempotency.begin", return_value=None
        ), mock.patch("services.db.idempotency.complete") as complete, mock.patch(
            "services.proposals.drafts.create_draft", return_value=draft
        ) as create:
            response = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": "c", "title": "t", "claim_text": "x"},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["draft"]["draft_id"], "d1")
        create.assert_called_once()
        complete.assert_called_once()
        stored = {
            "ok": True,
            "draft": {"draft_id": "d_stored", "state": "editing"},
        }
        with mock.patch(
            "services.db.idempotency.begin", return_value=stored
        ), mock.patch("services.proposals.drafts.create_draft") as create:
            replay = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": "c", "title": "t", "claim_text": "x"},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(replay.get_json()["draft"]["draft_id"], "d_stored")
        create.assert_not_called()

    def test_create_draft_conflict_in_progress_and_value_error(self) -> None:
        from services.db.idempotency import (
            IdempotencyConflict,
            IdempotencyInProgress,
        )

        with mock.patch(
            "services.db.idempotency.begin",
            side_effect=IdempotencyConflict("digest mismatch"),
        ):
            conflict = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": "c"},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(conflict.status_code, 409)
        with mock.patch(
            "services.db.idempotency.begin",
            side_effect=IdempotencyInProgress("in progress"),
        ):
            in_progress = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": "c"},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(in_progress.status_code, 409)
        with mock.patch(
            "services.db.idempotency.begin", return_value=None
        ), mock.patch("services.db.idempotency.fail") as fail, mock.patch(
            "services.proposals.drafts.create_draft",
            side_effect=ValueError("claim required"),
        ):
            invalid = self.client.post(
                "/api/claim-proposals/drafts",
                json={"claim_id": ""},
                headers={"Idempotency-Key": "k1"},
            )
        self.assertEqual(invalid.status_code, 400)
        fail.assert_called_once()

    def test_submit_draft_success_and_value_error(self) -> None:
        result = {
            "proposal": {"proposal_id": "p1", "state": "pending_review"},
            "replayed": False,
        }
        with mock.patch(
            "services.proposals.drafts.submit_draft", return_value=result
        ) as submit:
            response = self.client.post(
                "/api/claim-proposals/drafts/d1/submit"
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])
        self.assertEqual(
            response.get_json()["proposal"]["state"], "pending_review"
        )
        submit.assert_called_once()
        with mock.patch(
            "services.proposals.drafts.submit_draft",
            side_effect=ValueError("draft not found"),
        ):
            invalid = self.client.post(
                "/api/claim-proposals/drafts/d1/submit"
            )
        self.assertEqual(invalid.status_code, 400)

    def test_batch_review_success_and_error_mapping(self) -> None:
        with mock.patch(
            "services.proposals.review.review_batch",
            return_value={"results": []},
        ) as review:
            response = self.client.post(
                "/api/claim-proposals/batch-review",
                json={
                    "batch_op_id": "b1",
                    "action": "approve",
                    "items": [{"proposal_id": "p1"}],
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])
        review.assert_called_once()
        with mock.patch(
            "services.proposals.review.review_batch",
            side_effect=ValueError("invalid action"),
        ):
            invalid = self.client.post(
                "/api/claim-proposals/batch-review",
                json={"action": "delete", "items": []},
            )
        self.assertEqual(invalid.status_code, 400)
        with mock.patch(
            "services.proposals.review.review_batch",
            side_effect=ValueError("IDEMPOTENCY_MISMATCH"),
        ):
            mismatch = self.client.post(
                "/api/claim-proposals/batch-review",
                json={"action": "approve", "items": []},
            )
        self.assertEqual(mismatch.status_code, 409)


if __name__ == "__main__":
    unittest.main()
