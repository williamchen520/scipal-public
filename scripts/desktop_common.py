"""Shared desktop shell helpers that do not import the SciPal backend."""
from __future__ import annotations

import urllib.parse


def remote_target(url: str) -> str:
    parsed = urllib.parse.urlsplit(str(url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("remote URL must be http(s) with a host")
    return url
