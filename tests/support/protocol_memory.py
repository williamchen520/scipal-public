"""In-memory protocol registry for tests."""

from __future__ import annotations

from pathlib import Path


_PROTOCOLS: dict[str, dict[str, str]] = {}


def register_protocol(protocol_id: str, title: str = "", *, db_path="unused") -> None:
    _PROTOCOLS.setdefault(str(Path(db_path)), {})[protocol_id] = title


def protocol_exists(protocol_id: str, *, db_path="unused") -> bool:
    return protocol_id in _PROTOCOLS.get(str(Path(db_path)), {})
