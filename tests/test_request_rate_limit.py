"""L-7: per-actor frequency limits for expensive QA/review endpoints."""

from __future__ import annotations

import os
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from services.db.login_rate_limit_store import LoginLimiterUnavailable
from services.security.request_rate_limit import (
    SharedWindowRateLimiter,
    WindowRateLimiter,
)


class WindowRateLimiterTests(unittest.TestCase):
    def test_limit_resets_after_window(self) -> None:
        limiter = WindowRateLimiter()
        with mock.patch(
            "services.security.request_rate_limit.time.monotonic",
            side_effect=[100.0, 100.0, 100.0, 161.0, 161.0],
        ):
            self.assertTrue(limiter.allow("qa:alice", 2, 60.0))
            self.assertTrue(limiter.allow("qa:alice", 2, 60.0))
            self.assertFalse(limiter.allow("qa:alice", 2, 60.0))
            self.assertTrue(limiter.allow("qa:alice", 2, 60.0))
            self.assertTrue(limiter.allow("qa:alice", 2, 60.0))

    def test_keys_are_independent(self) -> None:
        limiter = WindowRateLimiter()
        self.assertTrue(limiter.allow("qa:ask:alice", 1, 60.0))
        self.assertFalse(limiter.allow("qa:ask:alice", 1, 60.0))
        self.assertTrue(limiter.allow("qa:ask:bob", 1, 60.0))


class SharedWindowRateLimiterTests(unittest.TestCase):
    def test_uses_shared_store_when_configured(self) -> None:
        class Store:
            def __init__(self, allowed=True):
                self.allowed = allowed
                self.calls = []

            def reserve(self, scope, key, *, limit, window):
                self.calls.append((scope, key, limit, window))
                return SimpleNamespace(allowed=self.allowed, count=1, retry_after=0.0)

        store = Store()
        limiter = SharedWindowRateLimiter(shared_store=store)
        self.assertTrue(limiter.allow("qa:ask:alice", 3, 60.0))
        self.assertEqual(
            store.calls,
            [("llm_rate", "qa:ask:alice", 3, 60.0)],
        )
        denied = SharedWindowRateLimiter(shared_store=Store(allowed=False))
        self.assertFalse(denied.allow("qa:ask:alice", 3, 60.0))

    def test_shared_store_unavailable_is_propagated(self) -> None:
        class Store:
            def reserve(self, *args, **kwargs):
                raise LoginLimiterUnavailable("down")

        limiter = SharedWindowRateLimiter(shared_store=Store())
        with self.assertRaises(LoginLimiterUnavailable):
            limiter.allow("qa:ask:alice", 3, 60.0)

    def test_no_shared_store_uses_local_fallback(self) -> None:
        with mock.patch(
            "services.security.request_rate_limit._shared_store",
            return_value=None,
        ):
            limiter = SharedWindowRateLimiter()
            self.assertTrue(limiter.allow("qa:ask:alice", 1, 60.0))
            self.assertFalse(limiter.allow("qa:ask:alice", 1, 60.0))


class HeavyEndpointRateLimitTests(unittest.TestCase):
    def test_qa_ask_rate_limited_but_other_bucket_remains(self) -> None:
        from tests.test_core_qa_routes import make_app

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            first = client.post("/api/qa/ask", json={"question": "q"})
            second = client.post("/api/qa/ask", json={"question": "q"})
            other = client.post("/api/qa/ask_async", json={"question": "q"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)
        self.assertEqual(other.status_code, 200)

    def test_review_outline_rate_limited(self) -> None:
        from tests.test_review_actions_routes import make_app

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            first = client.post("/api/review/outline", json={"topic": "sepsis"})
            second = client.post("/api/review/outline", json={"topic": "sepsis"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_agentic_search_get_rate_limited(self) -> None:
        from tests.test_core_qa_routes import make_app

        class FakeAgentic:
            def __init__(self, **kwargs):
                pass

            def search(self, q, paper_id=None, top_paragraphs=6):
                return {"query": q, "entities": []}

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.search.agentic_search.AgenticSearcher", FakeAgentic
        ):
            first = client.get("/api/agentic/search?q=sepsis")
            second = client.get("/api/agentic/search?q=sepsis")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_agentic_search_post_rate_limited(self) -> None:
        from tests.test_core_qa_routes import make_app

        class FakeAgentic:
            def __init__(self, **kwargs):
                pass

            def search(self, q, paper_id=None, top_paragraphs=6):
                return {"query": q, "entities": []}

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.search.agentic_search.AgenticSearcher", FakeAgentic
        ):
            first = client.post("/api/agentic/search", json={"q": "sepsis"})
            second = client.post("/api/agentic/search", json={"q": "sepsis"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_agentic_search_async_rate_limited(self) -> None:
        from tests.test_core_qa_routes import make_app

        class FakeAgentic:
            def __init__(self, **kwargs):
                pass

            def search(self, q, paper_id=None, top_paragraphs=6):
                return {"query": q, "entities": []}

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.search.agentic_search.AgenticSearcher", FakeAgentic
        ):
            first = client.post(
                "/api/agentic/search_async", json={"q": "sepsis"}
            )
            second = client.post(
                "/api/agentic/search_async", json={"q": "sepsis"}
            )
            time.sleep(0.05)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_review_search_and_assign_rate_limited(self) -> None:
        from tests.test_review_actions_routes import OUTLINE, make_app

        client = make_app().test_client()
        payload = {"outline": OUTLINE, "topic": "sepsis"}
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.review.review_generator.search_and_assign_papers",
            return_value=(OUTLINE, []),
        ):
            first = client.post("/api/review/search_and_assign", json=payload)
            second = client.post("/api/review/search_and_assign", json=payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def _generate_client(self):
        from tests.test_review_actions_routes import make_app

        class FakeGenerator:
            def __init__(self):
                self.use_llm_verification = False
                self._last_draft = {}
                self._last_evidence_cards = []

            def generate(self, **kwargs):
                return SimpleNamespace(
                    topic=kwargs["topic"],
                    markdown="# draft",
                    references=[],
                    stats={},
                    warnings=[],
                    relations=[],
                    conflicts=[],
                )

        return make_app(available=True, generator=FakeGenerator()).test_client()

    def test_review_generate_get_rate_limited(self) -> None:
        client = self._generate_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            first = client.get("/api/review/generate?topic=sepsis")
            second = client.get("/api/review/generate?topic=sepsis")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_review_generate_post_rate_limited(self) -> None:
        client = self._generate_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            first = client.post("/api/review/generate", json={"topic": "sepsis"})
            second = client.post("/api/review/generate", json={"topic": "sepsis"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_review_generate_async_rate_limited(self) -> None:
        from tests.test_review_actions_routes import make_app

        client = make_app().test_client()
        env = {
            "SCIPAL_LLM_RATE_LIMIT": "1",
            "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            first = client.post(
                "/api/review/generate_async", json={"topic": "sepsis"}
            )
            second = client.post(
                "/api/review/generate_async", json={"topic": "sepsis"}
            )
            time.sleep(0.05)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_qa_rate_limit_store_unavailable_returns_503(self) -> None:
        from tests.test_core_qa_routes import make_app

        class DownStore:
            def reserve(self, *args, **kwargs):
                raise LoginLimiterUnavailable("down")

        client = make_app().test_client()
        with mock.patch(
            "services.security.request_rate_limit._shared_store",
            return_value=DownStore(),
        ), mock.patch.dict(
            os.environ,
            {
                "SCIPAL_AUTH_REQUIRED": "0",
                "SCIPAL_LLM_RATE_LIMIT": "10",
                "SCIPAL_LLM_RATE_WINDOW_SECONDS": "60",
            },
            clear=False,
        ):
            response = client.post("/api/qa/ask", json={"question": "q"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error"], "rate limit store unavailable")


if __name__ == "__main__":
    unittest.main()
