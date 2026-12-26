"""E6 unified error taxonomy and recovery boundaries.

The taxonomy answers one question before retry logic: is this error
transient (safe to retry), recoverable (user/config/code fix), or fatal
(block and require review)? Existing worker classes are preserved through a
legacy_class field.
"""

from __future__ import annotations

import errno
import socket
import subprocess
from dataclasses import dataclass

TRANSIENT_ERRNOS = {
    errno.ECONNRESET,
    errno.ECONNREFUSED,
    errno.ECONNABORTED,
    errno.ETIMEDOUT,
    errno.EHOSTUNREACH,
    errno.ENETUNREACH,
}

TRANSIENT_TERMS = (
    "timeout", "timed_out", "unavailable", "connection", "rate_limit",
    "worker_error", "runner_error", "scheduler", "lease_", "retry",
)
RECOVERABLE_TERMS = (
    "invalid", "missing", "validation", "contract", "approval", "parameter",
    "schema", "config", "input", "bad_request", "not_approved",
)
FATAL_TERMS = (
    "permission", "forbidden", "unauthorized", "corruption", "corrupt",
    "hash_mismatch", "checksum", "integrity", "security", "policy_denied",
    "unknown_outcome", "side_effect_conflict",
)


@dataclass(frozen=True)
class ErrorClassification:
    category: str
    retryable: bool
    recovery_action: str
    code: str
    legacy_class: str
    message: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "category": self.category,
            "retryable": self.retryable,
            "recovery_action": self.recovery_action,
            "code": self.code,
            "legacy_class": self.legacy_class,
            "message": self.message,
        }


def _classification(
    category: str,
    retryable: bool,
    recovery_action: str,
    code: str,
    legacy_class: str,
    message: str = "",
) -> ErrorClassification:
    return ErrorClassification(
        category=category,
        retryable=retryable,
        recovery_action=recovery_action,
        code=code,
        legacy_class=legacy_class,
        message=message[:500],
    )


def _text_has(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def classify_error_code(code: str, *, message: str = "") -> ErrorClassification:
    value = str(code or "").strip().lower()
    text = f"{value} {message}".lower()
    if value in {"unknown_outcome"} or "unknown_outcome" in text:
        return _classification("fatal", False, "manual_review", "unknown_outcome", "unknown_outcome", message)
    if value in {"side_effect_conflict"} or "side_effect_conflict" in text:
        return _classification("fatal", False, "block", "side_effect_conflict", "side_effect_conflict", message)
    if _text_has(text, FATAL_TERMS):
        return _classification("fatal", False, "block", value or "fatal_error", "permanent", message)
    if _text_has(text, TRANSIENT_TERMS):
        return _classification("transient", True, "retry", value or "transient_error", "transient", message)
    if _text_has(text, RECOVERABLE_TERMS):
        return _classification("recoverable", False, "user_fix", value or "invalid_input", "permanent", message)
    return _classification("fatal", False, "manual_review", value or "unknown_error", "permanent", message)


def classify_exception(exc: BaseException) -> ErrorClassification:
    code = str(getattr(exc, "code", "") or "")
    name = type(exc).__name__
    message = str(exc)
    if code == "unknown_outcome" or name in {"TaskUnknownOutcomeError", "HpcUnknownOutcomeError"}:
        return _classification("fatal", False, "manual_review", "unknown_outcome", "unknown_outcome", message)
    if code == "side_effect_conflict" or name in {"TaskSideEffectConflictError"}:
        return _classification("fatal", False, "block", "side_effect_conflict", "side_effect_conflict", message)
    if isinstance(exc, (TimeoutError, ConnectionError, socket.timeout, subprocess.TimeoutExpired)):
        return _classification("transient", True, "retry", "transient", "transient", message)
    if isinstance(exc, OSError) and exc.errno in TRANSIENT_ERRNOS:
        return _classification("transient", True, "retry", "transient", "transient", message)
    if isinstance(exc, PermissionError):
        return _classification("fatal", False, "block", "permission_denied", "permanent", message)
    if isinstance(exc, (ValueError, TypeError, KeyError)):
        return _classification("recoverable", False, "user_fix", "invalid_input", "permanent", message)
    if code:
        classified = classify_error_code(code, message=message)
        if classified.legacy_class != "permanent" or _text_has(
            f"{code} {message}".lower(), TRANSIENT_TERMS + FATAL_TERMS + RECOVERABLE_TERMS,
        ):
            return classified
    return _classification("fatal", False, "manual_review", code or "unknown_error", "permanent", message)


def should_retry(attempts: int, classification: ErrorClassification, max_attempts: int) -> bool:
    return bool(classification.retryable and attempts < max(1, max_attempts))
