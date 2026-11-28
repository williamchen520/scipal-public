"""Test-environment guard: forbid production DSNs for the full local suite."""
from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlparse

PRODUCTION_DATABASES = {
    "scipal_core",
    "scipal_rebuild",
    "scipal_code",
    "scipal_docs",
    "scipal_trace",
}
TEST_MARKERS = ("test", "dev", "staging")
REQUIRED_KEYS = (
    "SCIPAL_PG_DSN",
    "SCIPAL_CORE_DSN",
    "SCIPAL_PG_CORPUS_DSN",
)


def load_env_file(path: str | Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def database_name(dsn: str) -> str:
    text = (dsn or "").strip()
    if not text:
        return ""
    if text.startswith("postgresql://") or text.startswith("postgres://"):
        return urlparse(text).path.lstrip("/").split("?")[0]
    for part in text.split():
        if part.startswith("dbname="):
            return part.split("=", 1)[1]
    return ""


def validate_env(env: Mapping[str, str]) -> list[str]:
    errors: list[str] = []
    for key in REQUIRED_KEYS:
        dsn = env.get(key, "").strip()
        if not dsn:
            errors.append(f"{key} is required")
            continue
        name = database_name(dsn)
        if not name:
            errors.append(f"{key}: cannot parse database name")
            continue
        if name in PRODUCTION_DATABASES:
            errors.append(f"{key}: production database {name!r} is forbidden")
        elif not any(marker in name.lower() for marker in TEST_MARKERS):
            errors.append(f"{key}: database {name!r} has no test/dev/staging marker")
    return errors


def current_env() -> dict[str, str]:
    return {key: value for key, value in os.environ.items()}
