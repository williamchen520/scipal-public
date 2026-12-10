"""ETH-05: decide whether retrieved text may leave for a cloud LLM."""

from __future__ import annotations

import os

CLOUD_PROVIDERS = {"openai", "deepseek", "anthropic", "dashscope", "azure"}
BLOCKED_LICENSES = {"nc", "nd", "unknown", "user-upload", "all-rights-reserved"}


def is_cloud(provider: str) -> bool:
    return (provider or "").lower() in CLOUD_PROVIDERS


def _normalize(license_value: str) -> str:
    return (license_value or "").strip().lower().replace("_", "-").replace(" ", "-")


def may_export(license_value: str, source: str = "", confirmed: bool = False) -> bool:
    """NC / ND / unknown / user-upload text needs explicit confirmation."""
    if confirmed:
        return True
    if _normalize(source) in {"user-upload", "upload"}:
        return False
    value = _normalize(license_value)
    if not value:
        return False
    return not any(blocked in value for blocked in BLOCKED_LICENSES)


def require_exportable(license_value: str, source: str = "", confirmed: bool = False) -> None:
    if not may_export(license_value, source=source, confirmed=confirmed):
        raise PermissionError(
            "cloud LLM export blocked: license/source requires explicit confirmation"
        )


def confirmation_from_env() -> bool:
    return os.environ.get("SCIPAL_CLOUD_EXPORT_CONFIRMED", "0") == "1"
