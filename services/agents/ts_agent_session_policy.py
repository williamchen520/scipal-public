"""Session retention, redaction and extension allowlist policy for TS Agent."""
from __future__ import annotations

from typing import Any

SESSION_RETENTION_HOURS = {
    "public": 30 * 24,
    "metadata_only": 30 * 24,
    "schema_only": 7 * 24,
    "approved_data": 24,
    "restricted": 24,
    "mixed": 24,
}
DEFAULT_SESSION_RETENTION_HOURS = 7 * 24
DENIED_KEYS = frozenset({
    "raw", "rows", "records", "samples", "payload", "content", "patients",
    "patient_rows", "secret", "token", "dsn", "password",
})
DEFAULT_EXTENSION_ALLOWLIST: dict[str, tuple[str, ...]] = {}


class SessionPolicyError(ValueError):
    def __init__(self, message: str, code: str = "session_policy_error") -> None:
        super().__init__(message)
        self.code = code


def session_retention_hours(data_class: str) -> int:
    value = str(data_class or "").strip().lower()
    if value == "raw":
        raise SessionPolicyError("raw data cannot enter provider session", "raw_not_allowed")
    return SESSION_RETENTION_HOURS.get(value, DEFAULT_SESSION_RETENTION_HOURS)


def redact_session_payload(value: Any) -> Any:
    """Recursively remove raw/secret-like keys from a provider session payload."""
    if isinstance(value, dict):
        return {
            key: redact_session_payload(item)
            for key, item in value.items()
            if str(key).lower() not in DENIED_KEYS
        }
    if isinstance(value, list):
        return [redact_session_payload(item) for item in value]
    return value


def authorize_extension(
    extension_id: str,
    version: str,
    *,
    allowlist: dict[str, tuple[str, ...]] | None = None,
    first_party: bool = False,
) -> dict[str, Any]:
    """Extensions are denied unless first-party and explicitly allowlisted."""
    if not first_party:
        return {
            "allowed": False, "extension_id": extension_id, "version": version,
            "reason": "third_party_extension_forbidden",
        }
    allowed = DEFAULT_EXTENSION_ALLOWLIST if allowlist is None else allowlist
    versions = tuple(str(item) for item in allowed.get(str(extension_id), ()))
    if not versions:
        return {
            "allowed": False, "extension_id": extension_id, "version": version,
            "reason": "extension_not_allowlisted",
        }
    if str(version) not in versions:
        return {
            "allowed": False, "extension_id": extension_id, "version": version,
            "reason": "extension_version_not_allowlisted",
        }
    return {
        "allowed": True, "extension_id": extension_id, "version": version,
        "reason": "allowed",
    }
