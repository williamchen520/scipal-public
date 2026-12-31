"""M-15: agentic search must pass workspace-scoped paper filters to every hop."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from flask import Flask

from routes.qa import build_qa_blueprint
from services.search.agentic_search import AgenticSearcher


class _ScopedRetriever:
    def __init__(self) -> None:
        self.calls = []

    def retrieve(self, query, **kwargs):
        self.calls.append((query, kwargs))
        if len(self.calls) > 1:
            return {
                "paragraphs": [
                    {"para_id": "p2", "paper_id": "paper2", "text": "BRCA1 result"}
                ],
                "papers": [{"paper_id": "paper2", "title": "Paper 2"}],
            }
        return {
            "paragraphs": [
                {"para_id": "p1", "paper_id": "paper1", "text": "TP53 result"}
            ],
            "papers": [{"paper_id": "paper1", "title": "Paper 1"}],
        }


class AgenticScopeTests(unittest.TestCase):
    def test_allowed_paper_ids_are_forwarded_on_every_hop(self) -> None:
        retriever = _ScopedRetriever()
        searcher = AgenticSearcher(
            retriever=retriever,
            max_hops=1,
            min_coverage=0.6,
        )
        result = searcher.search(
            "TP53 and BRCA1",
            allowed_paper_ids={"paper1", "paper2"},
        )
        self.assertEqual(len(retriever.calls), 2)
        for _query, kwargs in retriever.calls:
            self.assertEqual(kwargs["allowed_paper_ids"], {"paper1", "paper2"})
        self.assertEqual(
            {p["paper_id"] for p in result["paragraphs"]},
            {"paper1", "paper2"},
        )


class _FakeTaskManager:
    def create_task(self, kind):
        return "t1"

    def claim_task(self, task_id):
        return True

    def is_cancelled(self, task_id):
        return False

    def cancel_task(self, task_id):
        return True

    def update_progress(self, task_id, message):
        pass

    def complete_task(self, task_id, result):
        self.result = result

    def fail_task(self, task_id, reason):
        self.reason = reason


class _FakeAgentic:
    calls = []

    def __init__(self, **kwargs):
        pass

    def search(self, query, **kwargs):
        self.__class__.calls.append((query, kwargs))
        return {"query": query, "entities": []}


class AgenticRouteScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeAgentic.calls = []
        self.tasks = _FakeTaskManager()
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_qa_blueprint(
                get_qa_service=lambda: object(),
                get_retriever=lambda: None,
                get_task_manager=lambda: self.tasks,
            )
        )
        self.client = app.test_client()

    def _run(self, path, body):
        with mock.patch("routes.qa.resolve_workspace", return_value="ws_a"), \
             mock.patch("routes.qa.allowed_paper_ids", return_value={"paper_a"}), \
             mock.patch("routes.qa.auth_required", return_value=True), \
             mock.patch("routes.qa.submit_background", side_effect=lambda fn: fn()), \
             mock.patch("services.search.agentic_search.AgenticSearcher", _FakeAgentic):
            return self.client.post(path, json=body)

    def test_sync_route_passes_scoped_ids(self) -> None:
        response = self._run(
            "/api/agentic/search", {"q": "sepsis", "paper_id": "paper_a"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            _FakeAgentic.calls[-1][1]["allowed_paper_ids"], {"paper_a"}
        )

    def test_sync_route_rejects_cross_workspace_paper(self) -> None:
        response = self._run(
            "/api/agentic/search", {"q": "sepsis", "paper_id": "paper_b"}
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(_FakeAgentic.calls, [])

    def test_async_route_passes_scoped_ids(self) -> None:
        response = self._run(
            "/api/agentic/search_async", {"q": "sepsis", "paper_id": "paper_a"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("task_id", response.get_json())
        self.assertEqual(
            _FakeAgentic.calls[-1][1]["allowed_paper_ids"], {"paper_a"}
        )


if __name__ == "__main__":
    unittest.main()
