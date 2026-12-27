"""S9 Phase 2 worker helpers."""

from __future__ import annotations

import unittest
from unittest import mock

from services.scheduler.retry import (
    TaskSideEffectConflictError,
    TaskUnknownOutcomeError,
    classify_task_error,
    should_retry,
)
from services.scheduler.worker import backoff_seconds, claim, validate_paper_input
from services.runtime.error_taxonomy import classify_error_code, classify_exception


class WorkerHelpersTests(unittest.TestCase):
    def test_backoff(self) -> None:
        self.assertEqual(backoff_seconds(1), 5)
        self.assertEqual(backoff_seconds(2), 30)
        self.assertEqual(backoff_seconds(3), 120)

    def test_paper_input(self) -> None:
        self.assertEqual(validate_paper_input({"paper_id": "p1"}), "p1")
        with self.assertRaises(ValueError):
            validate_paper_input({})

    def test_transient_errors_are_retryable(self) -> None:
        self.assertEqual(classify_task_error(TimeoutError("slow")), "transient")
        self.assertEqual(classify_task_error(ConnectionError("reset")), "transient")
        self.assertTrue(should_retry(1, "transient", 3))
        self.assertFalse(should_retry(3, "transient", 3))

    def test_permanent_errors_are_not_retried(self) -> None:
        self.assertEqual(classify_task_error(ValueError("bad input")), "permanent")
        self.assertFalse(should_retry(1, "permanent", 3))

    def test_unknown_outcome_and_conflict_are_not_retried(self) -> None:
        self.assertEqual(classify_task_error(TaskUnknownOutcomeError("unknown")), "unknown_outcome")
        self.assertEqual(classify_task_error(TaskSideEffectConflictError("conflict")), "side_effect_conflict")
        self.assertFalse(should_retry(1, "unknown_outcome", 3))
        self.assertFalse(should_retry(1, "side_effect_conflict", 3))

    def test_claim_serializes_with_project_quota_filters(self) -> None:
        class _Cursor:
            def __init__(self, row):
                self.row = row

            def fetchone(self):
                return self.row

        class _Pg:
            def __init__(self):
                self.queries = []
                self.commits = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, query, params=None):
                self.queries.append(query)
                if "UPDATE agent_tasks" in query:
                    return _Cursor({"task_id": "t1", "status": "running"})
                return _Cursor(None)

            def commit(self):
                self.commits += 1

        pg = _Pg()
        with mock.patch("services.scheduler.worker.core_connection", return_value=pg):
            row = claim("w1")
        self.assertEqual(row["task_id"], "t1")
        self.assertEqual(pg.commits, 1)
        self.assertEqual(len(pg.queries), 2)
        self.assertIn("pg_advisory_xact_lock", pg.queries[0])
        self.assertIn("project_quotas", pg.queries[1])
        self.assertIn("max_running", pg.queries[1])
        self.assertIn("task_type_limits", pg.queries[1])
        self.assertIn("high", pg.queries[1])


class ErrorTaxonomyTests(unittest.TestCase):
    def test_transient_recoverable_and_fatal_exception_categories(self):
        transient = classify_exception(TimeoutError("slow"))
        self.assertEqual(transient.category, "transient")
        self.assertTrue(transient.retryable)
        self.assertEqual(transient.recovery_action, "retry")
        recoverable = classify_exception(ValueError("bad input"))
        self.assertEqual(recoverable.category, "recoverable")
        self.assertFalse(recoverable.retryable)
        self.assertEqual(recoverable.recovery_action, "user_fix")
        fatal = classify_exception(PermissionError("denied"))
        self.assertEqual(fatal.category, "fatal")
        self.assertFalse(fatal.retryable)
        self.assertEqual(fatal.recovery_action, "block")
        manual = classify_exception(TaskUnknownOutcomeError("unknown"))
        self.assertEqual(manual.category, "fatal")
        self.assertEqual(manual.recovery_action, "manual_review")

    def test_error_code_mapping_preserves_recovery_boundaries(self):
        self.assertEqual(classify_error_code("hpc_timeout").category, "transient")
        self.assertEqual(classify_error_code("parameter_range").category, "recoverable")
        self.assertEqual(classify_error_code("hash_mismatch").category, "fatal")
        self.assertEqual(classify_error_code("site_allowlist_denied").category, "fatal")


if __name__ == "__main__":
    unittest.main()
