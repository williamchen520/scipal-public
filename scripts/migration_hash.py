"""Canonical hashing for generated integrity locks."""

from __future__ import annotations

import hashlib
from pathlib import Path


def canonical_bytes(path: Path) -> bytes:
    """Hash content independent of CRLF/LF checkout normalization."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def canonical_sha256(path: Path) -> str:
    return hashlib.sha256(canonical_bytes(path)).hexdigest()
