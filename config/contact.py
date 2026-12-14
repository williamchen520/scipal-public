"""Central contact identity for outbound scholarly APIs (ETH-06/07)."""

from __future__ import annotations

import os
from pathlib import Path

PLACEHOLDERS = {
    "",
    "scipal@example.org",
    "you@example.com",
    "contact@your-domain.example",
}


def version() -> str:
    try:
        return Path("VERSION").read_text(encoding="utf-8-sig").strip().lstrip("\ufeff") or "dev"
    except OSError:
        return "dev"


def contact_email() -> str:
    return os.environ.get("SCIPAL_CONTACT_EMAIL", "").strip()


def require_contact_email() -> str:
    value = contact_email()
    if value in PLACEHOLDERS:
        raise RuntimeError("SCIPAL_CONTACT_EMAIL must be a real contact address")
    return value


def user_agent(app: str = "SciPal") -> str:
    email = contact_email()
    suffix = f" (mailto:{email})" if email and email not in PLACEHOLDERS else ""
    return f"{app}/{version()}{suffix}"
