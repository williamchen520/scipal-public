"""Canonical JSON helpers for signed and hashed governance evidence."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def dumps(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()
