"""LLM timeout/retry behaviour: a hung Ollama call must fail fast, not hang a run."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import requests

from services.review.llm_client import (
    LLMClient,
    LLMError,
    create_llm_client,
    resolve_max_retries,
)


class LLMTimeoutTests(unittest.TestCase):
    def _client(self) -> LLMClient:
        return LLMClient(timeout=1, max_retries=2, retry_delay=0)

    def test_timeout_is_retried_then_raised(self) -> None:
        client = self._client()
        calls = []

        def fake_post(*args, **kwargs):
            calls.append(kwargs.get("timeout"))
            raise requests.Timeout("simulated hang")

        with patch.object(client, "is_available", return_value=True), patch(
            "services.review.llm_client.requests.post", side_effect=fake_post
        ), patch("services.review.llm_client.time.sleep"):
            with self.assertRaises(LLMError) as ctx:
                client.chat("sys", "user")

        self.assertEqual(len(calls), 2)
        self.assertIn("超时", str(ctx.exception))
        self.assertIn("ollama stop", str(ctx.exception))

    def test_generic_error_keeps_retry_message(self) -> None:
        client = self._client()

        with patch.object(client, "is_available", return_value=True), patch(
            "services.review.llm_client.requests.post", side_effect=RuntimeError("boom")
        ), patch("services.review.llm_client.time.sleep"):
            with self.assertRaises(LLMError) as ctx:
                client.chat("sys", "user")

        self.assertIn("boom", str(ctx.exception))

    def test_defaults_come_from_env(self) -> None:
        import os

        with patch.dict(os.environ, {}, clear=False):
            os.environ["SCIPAL_LLM_TIMEOUT"] = "42"
            os.environ["SCIPAL_LLM_RETRIES"] = "3"
            os.environ.pop("SCIPAL_LLM_MAX_RETRIES", None)
            client = LLMClient()
        self.assertEqual(client.timeout, 42)
        self.assertEqual(client.max_retries, 3)

    def test_retry_override_precedence(self) -> None:
        import os

        with patch.dict(
            os.environ,
            {"SCIPAL_LLM_MAX_RETRIES": "4", "SCIPAL_LLM_RETRIES": "3"},
            clear=False,
        ):
            self.assertEqual(LLMClient(max_retries=2).max_retries, 2)
            self.assertEqual(LLMClient().max_retries, 4)
            self.assertEqual(create_llm_client().max_retries, 4)
        with patch.dict(os.environ, {"SCIPAL_LLM_RETRIES": "3"}, clear=False):
            os.environ.pop("SCIPAL_LLM_MAX_RETRIES", None)
            self.assertEqual(LLMClient().max_retries, 3)
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_LLM_MAX_RETRIES", None)
            os.environ.pop("SCIPAL_LLM_RETRIES", None)
            self.assertEqual(LLMClient().max_retries, 1)

    def test_retry_value_bounds_and_invalid_env(self) -> None:
        self.assertEqual(resolve_max_retries(0), 1)
        self.assertEqual(resolve_max_retries(99), 10)
        self.assertEqual(resolve_max_retries("bad"), 1)
        self.assertEqual(
            resolve_max_retries(
                environ={"SCIPAL_LLM_MAX_RETRIES": "nope"}
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
