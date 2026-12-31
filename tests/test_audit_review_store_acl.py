"""P1-03/P1-04 regressions: persisted review details enforce workspace ACL."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask, request

from routes.review_actions import build_review_actions_blueprint
from routes.reviews import build_reviews_blueprint
from services.review.models import (
    EvidenceCard,
    ReviewDraft,
    ReviewOutline,
    ReviewOutput,
    ReviewSentence,
    SentenceStatus,
)
from services.review.review_store import FileReviewStore
from services.security.principal import Principal, set_current


def _payload() -> tuple[ReviewOutput, ReviewDraft, list[EvidenceCard]]:
    card = EvidenceCard(evidence_id="ev1", paper_id="p1", para_id="a1", content="c")
    sentence = ReviewSentence(
        sentence_id="s1",
        section_id="sec1",
        text="claim",
        evidence_ids=["ev1"],
        status=SentenceStatus.VERIFIED,
    )
    draft = ReviewDraft(
        topic="demo",
        outline=ReviewOutline(topic="demo"),
        sentences=[sentence],
        evidence_cards={"ev1": card},
    )
    return ReviewOutput(topic="demo", markdown="# demo"), draft, [card]


class ReviewStoreAclTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.store = FileReviewStore(self.tmp.name, ttl_seconds=60)
        self.app = Flask(__name__)
        self.app.register_blueprint(
            build_reviews_blueprint(
                db_path=Path(self.tmp.name) / "reviews.db",
                log=self.app.logger,
                get_review_store=lambda: self.store,
            )
        )

        @self.app.before_request
        def _principal():
            user = request.headers.get("X-Test-User", "")
            workspace = request.headers.get("X-Test-Workspace", "")
            if user:
                set_current(
                    Principal(user_id=user, workspace_id=workspace, owner=user)
                )

        self.client = self.app.test_client()

    def _store(self, *, owner_id="alice", workspace_id="ws1") -> str:
        output, draft, cards = _payload()
        return self.store.store(
            output,
            draft,
            cards,
            owner_id=owner_id,
            workspace_id=workspace_id,
        )

    def test_store_captures_request_scope(self) -> None:
        output, draft, cards = _payload()
        with self.app.test_request_context("/"):
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
            review_id = self.store.store(output, draft, cards)
        entry = self.store.get(review_id)
        self.assertIsNotNone(entry)
        self.assertEqual(entry["owner_id"], "alice")
        self.assertEqual(entry["workspace_id"], "ws1")
        self.assertEqual(entry["visibility"], "workspace")

    def test_detail_and_sentence_are_workspace_scoped(self) -> None:
        review_id = self._store()
        alice = {"X-Test-User": "alice", "X-Test-Workspace": "ws1"}
        bob_other = {"X-Test-User": "bob", "X-Test-Workspace": "ws2"}
        bob_same = {"X-Test-User": "bob", "X-Test-Workspace": "ws1"}

        response = self.client.get(f"/api/review/{review_id}", headers=alice)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["review_id"], review_id)
        self.assertNotIn("owner_id", body)
        self.assertNotIn("workspace_id", body)
        self.assertEqual(
            self.client.get(
                f"/api/review/{review_id}/sentence/s1", headers=alice
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(f"/api/review/{review_id}", headers=bob_other).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/review/{review_id}/sentence/s1", headers=bob_other
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/api/review/{review_id}", headers=bob_same).status_code,
            200,
        )

    def test_legacy_entry_without_workspace_is_denied(self) -> None:
        review_id = self._store(owner_id="", workspace_id="")
        response = self.client.get(
            f"/api/review/{review_id}",
            headers={"X-Test-User": "alice", "X-Test-Workspace": "ws1"},
        )
        self.assertEqual(response.status_code, 404)

    def test_local_mode_without_principal_keeps_read_access(self) -> None:
        review_id = self._store()
        self.assertEqual(self.client.get(f"/api/review/{review_id}").status_code, 200)


class AsyncReviewScopeCaptureTests(unittest.TestCase):
    """The background thread must not depend on Flask's request context."""

    def test_generate_async_passes_captured_scope_to_store(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        raw = Path(tmp.name)
        captured: dict = {}

        class FakeStore:
            def store(self, review_output, draft, evidence_cards, **kwargs):
                captured.update(kwargs)
                return "rev_async"

        class FakeTaskManager:
            def __init__(self):
                self.completed = None
                self.failed = None

            def create_task(self, kind):
                return "task_1"

            def complete_task(self, task_id, result):
                self.completed = (task_id, result)

            def fail_task(self, task_id, reason):
                self.failed = (task_id, reason)

            def cancel_task(self, task_id):
                return True

        class FakeLLM:
            provider = "ollama"
            model = "fake"

            def is_available(self):
                return True

        class FakeReviewGenerator:
            def __init__(self, **kwargs):
                self.use_llm_verification = False
                self._last_draft = object()
                self._last_evidence_cards = []

            def generate(self, **kwargs):
                return ReviewOutput(topic="demo", markdown="# demo")

        manager = FakeTaskManager()
        app = Flask(__name__)
        app.register_blueprint(
            build_review_actions_blueprint(
                get_task_manager=lambda: manager,
                get_llm_client=FakeLLM,
                get_review_generator=lambda: None,
                get_review_store=FakeStore,
                get_outline_store=lambda: None,
                get_retriever=lambda: object(),
                db_path=raw / "reviews.db",
                log=app.logger,
            )
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        def run_in_thread(callback):
            thread = threading.Thread(target=callback)
            thread.start()
            thread.join(timeout=10)
            self.assertFalse(thread.is_alive())

        with mock.patch(
            "routes.review_actions.submit_background", side_effect=run_in_thread
        ), mock.patch(
            "services.review.review_generator.ReviewGenerator", FakeReviewGenerator
        ), mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False
        ):
            response = app.test_client().post(
                "/api/review/generate_async", json={"topic": "demo"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(captured, {"owner_id": "alice", "workspace_id": "ws1"})
        self.assertEqual(manager.failed, None)
        self.assertEqual(manager.completed[1]["review_id"], "rev_async")


if __name__ == "__main__":
    unittest.main()
