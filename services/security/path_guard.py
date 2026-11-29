"""Path boundary helpers for user-controlled files."""
from __future__ import annotations

import re
from pathlib import Path

from werkzeug.utils import secure_filename

PMCID_RE = re.compile(r"^PMC\d+$")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


class PathGuardError(ValueError):
    """A path is outside the allowed root or has an unsafe name."""


def validate_pmcid(value: str) -> str:
    text = str(value or "").strip().upper()
    if not PMCID_RE.match(text):
        raise PathGuardError(f"invalid PMCID: {value!r}")
    return text


def validate_id(value: str) -> str:
    text = str(value or "").strip()
    if not ID_RE.match(text):
        raise PathGuardError(f"invalid id: {value!r}")
    return text


def resolve_within(root: str | Path, value: str | Path, *, allow_absolute: bool = False) -> Path:
    root_path = Path(root).expanduser().resolve()
    raw = Path(str(value)).expanduser()
    if raw.is_absolute() and not allow_absolute:
        raise PathGuardError("absolute paths are not allowed")
    candidate = raw.resolve() if raw.is_absolute() else (root_path / raw).resolve()
    if not candidate.is_relative_to(root_path):
        raise PathGuardError("path is outside the allowed root")
    return candidate


def safe_filename(name: str) -> str:
    base = Path(str(name or "")).name
    cleaned = secure_filename(base).strip("._")
    if not cleaned:
        raise PathGuardError("empty or unsafe filename")
    return cleaned
