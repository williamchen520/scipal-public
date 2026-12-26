"""P0.23: worker error classification and retry decisions.

Unknown exceptions are treated as permanent by default. This is safer than
blindly retrying a task that may have produced an external side effect.
"""
from __future__ import annotations

from services.runtime.error_taxonomy import TRANSIENT_ERRNOS, classify_exception


class TaskUnknownOutcomeError(RuntimeError):
    """The task may have reached an external side effect; do not auto-retry."""


class TaskSideEffectConflictError(RuntimeError):
    """An idempotency key was reused with a different operation input."""


def classify_task_error(exc: BaseException) -> str:
    return classify_exception(exc).legacy_class


def should_retry(attempts: int, error_class: str, max_attempts: int) -> bool:
    return error_class == "transient" and attempts < max(1, max_attempts)


def failure_error_code(error_class: str) -> str:
    if error_class == "unknown_outcome":
        return "unknown_outcome"
    if error_class == "side_effect_conflict":
        return "side_effect_conflict"
    return "execution_error"
