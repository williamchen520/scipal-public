"""Verify historical regression seeds fail when the old behaviour is restored.

Each test runs one contract-bound regression test twice in-process:

1. against the current fixed implementation (must pass);
2. against a minimal mutation that restores the legacy behaviour (must fail).

The mutations are local mocks, so no repository files or production data are
changed. They make the "old implementation must fail" evidence reproducible.
"""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask, jsonify


def _run(test_name: str) -> unittest.TestResult:
    suite = unittest.defaultTestLoader.loadTestsFromName(test_name)
    result = unittest.TestResult()
    suite.run(result)
    return result


def _fail_open_code_app() -> Flask:
    """A legacy-like Code-RAG app that skipped token/workspace checks."""

    app = Flask("code_rag_fail_open")

    @app.get("/health")
    def health():
        return jsonify({"ok": True})

    return app


def _local_only_rate_limit(self, key: str, limit: int, window: float) -> bool:
    """Legacy behaviour: ignore the shared store and use a process-local window."""

    return self._local.allow(key, limit, window)


class RegressionSeedVerificationTests(unittest.TestCase):
    def _assert_seed_detects_old_behaviour(self, test_name: str, patch_target: str, replacement) -> None:
        baseline = _run(test_name)
        self.assertEqual(baseline.testsRun, 1, test_name)
        self.assertTrue(
            baseline.wasSuccessful(),
            f"current fixed implementation must pass {test_name}: "
            f"{baseline.failures + baseline.errors}",
        )
        with mock.patch(patch_target, replacement):
            mutant = _run(test_name)
        self.assertEqual(mutant.testsRun, 1, test_name)
        self.assertFalse(
            mutant.wasSuccessful(),
            f"regression seed {test_name} must fail when old behaviour is restored",
        )

    def test_l6_public_error_seed_fails_under_legacy_passthrough(self) -> None:
        self._assert_seed_detects_old_behaviour(
            "tests.test_public_error_layer.PublicErrorRuleTests."
            "test_5xx_is_fixed_and_nested_error_fields_are_redacted",
            "tests.test_public_error_layer.public_error",
            lambda payload, status, **kwargs: (payload, status),
        )

    def test_l7_rate_limit_seed_fails_under_local_only(self) -> None:
        self._assert_seed_detects_old_behaviour(
            "tests.test_request_rate_limit.SharedWindowRateLimiterTests."
            "test_uses_shared_store_when_configured",
            "services.security.request_rate_limit.SharedWindowRateLimiter.allow",
            _local_only_rate_limit,
        )

    def test_l19_code_api_seed_fails_under_fail_open_app(self) -> None:
        self._assert_seed_detects_old_behaviour(
            "tests.test_code_rag_api.CodeRagApiTests."
            "test_missing_token_configuration_fails_closed",
            "tests.test_code_rag_api.create_app",
            _fail_open_code_app,
        )

    def test_l24_llm_retry_seed_fails_under_fixed_default(self) -> None:
        self._assert_seed_detects_old_behaviour(
            "tests.test_llm_timeout.LLMTimeoutTests.test_retry_override_precedence",
            "services.review.llm_client.resolve_max_retries",
            lambda *args, **kwargs: 1,
        )

    def test_l27_watch_profile_seed_fails_under_raw_get(self) -> None:
        self._assert_seed_detects_old_behaviour(
            "tests.test_watch_profile_cleanup.WatchRouteNormalizationTests."
            "test_get_list_returns_normalized_profiles",
            "routes.watch.normalize_profile_row",
            lambda row: row,
        )


if __name__ == "__main__":
    unittest.main()
