"""Per-response nonce CSP for legacy pages served directly by Flask."""

from __future__ import annotations

import re
import secrets

_INLINE_SCRIPT_RE = re.compile(r"<script(?![^>]*\bsrc\s*=)([^>]*)>", re.IGNORECASE)
_NONCE_ATTR_RE = re.compile(r"\snonce\s*=\s*([\"']).*?\1", re.IGNORECASE)


def create_nonce() -> str:
    return secrets.token_hex(16)


def add_inline_script_nonce(html: str, nonce: str) -> str:
    """Attach a per-response nonce to inline scripts, leaving src scripts alone."""
    if not nonce:
        raise ValueError("nonce must not be empty")

    def replace(match: re.Match[str]) -> str:
        attributes = _NONCE_ATTR_RE.sub("", match.group(1))
        return f'<script{attributes} nonce="{nonce}">'

    return _INLINE_SCRIPT_RE.sub(replace, html)


def content_security_policy(nonce: str) -> str:
    if not nonce:
        raise ValueError("nonce must not be empty")
    return (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "worker-src 'self'; "
        "frame-ancestors 'none'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "require-trusted-types-for 'script'; "
        "trusted-types default dompurify vue"
    )
