"""S9 Phase 2 worker helpers."""

from __future__ import annotations

import unittest

from services.scheduler.retry import (
    TaskSideEffectConflictError,
    TaskUnknownOutcomeError,
    classify_task_error,
    should_retry,
)
from services.scheduler.worker import backoff_seconds, validate_paper_input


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


if __name__ == "__main__":
    unittest.main()
