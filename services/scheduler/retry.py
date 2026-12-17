"""P0.23: worker error classification and retry decisions.

Unknown exceptions are treated as permanent by default. This is safer than
blindly retrying a task that may have produced an external side effect.
"""
from __future__ import annotations

import errno
import socket
import subprocess

TRANSIENT_ERRNOS = {
    errno.ECONNRESET,
    errno.ECONNREFUSED,
    errno.ECONNABORTED,
    errno.ETIMEDOUT,
    errno.EHOSTUNREACH,
    errno.ENETUNREACH,
}


class TaskUnknownOutcomeError(RuntimeError):
    """The task may have reached an external side effect; do not auto-retry."""


class TaskSideEffectConflictError(RuntimeError):
    """An idempotency key was reused with a different operation input."""


def classify_task_error(exc: BaseException) -> str:
    code = str(getattr(exc, "code", "") or "")
    if code == "side_effect_conflict":
        return "side_effect_conflict"
    if code == "unknown_outcome":
        return "unknown_outcome"
    if isinstance(exc, TaskSideEffectConflictError):
        return "side_effect_conflict"
    if isinstance(exc, TaskUnknownOutcomeError):
        return "unknown_outcome"
    if isinstance(exc, (TimeoutError, ConnectionError, socket.timeout, subprocess.TimeoutExpired)):
        return "transient"
    if isinstance(exc, OSError) and exc.errno in TRANSIENT_ERRNOS:
        return "transient"
    return "permanent"


def should_retry(attempts: int, error_class: str, max_attempts: int) -> bool:
    return error_class == "transient" and attempts < max(1, max_attempts)


def failure_error_code(error_class: str) -> str:
    if error_class == "unknown_outcome":
        return "unknown_outcome"
    if error_class == "side_effect_conflict":
        return "side_effect_conflict"
    return "execution_error"
