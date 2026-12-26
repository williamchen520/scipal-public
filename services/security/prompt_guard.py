"""Compatibility shim: prompt guard lives in utils for code_rag imports."""

from utils.prompt_guard import (  # noqa: F401
    INJECTION_PATTERNS,
    SECRET_KEY_RE,
    SECRET_PATTERNS,
    assess_prompt_injection,
    contains_secret,
    guard_external_text,
    redact_secrets,
    wrap_untrusted,
)
