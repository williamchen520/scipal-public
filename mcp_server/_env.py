"""Safe environment loading for DSH-facing MCP servers.

API-only MCP servers may read the API base/token from
``SCIPAL_API_ENV_FILE``. Database DSNs and unrelated secrets must never be
copied into the MCP process environment from that file.
"""
from __future__ import annotations

import os
from pathlib import Path

API_ENV_KEYS = frozenset({
    "SCIPAL_API_BASE",
    "SCIPAL_BASE_URL",
    "SCIPAL_API_URL",
    "SCIPAL_CODE_API_URL",
    "SCIPAL_API_TOKEN",
    "SCIPAL_INTERNAL_TOKEN",
    "SCIPAL_INTERNAL_USER_ID",
    "SCIPAL_INTERNAL_WORKSPACE_ID",
    "SCIPAL_DEFAULT_USER_ID",
    "SCIPAL_DEFAULT_WORKSPACE_ID",
    "SCIPAL_WORKSPACE_ID",
    "SCIPAL_CODE_WORKSPACE_ID",
    "SCIPAL_CODE_WORKSPACE_REQUIRED",
    "SCIPAL_MCP_IMPORT_ROOT",
    "NO_PROXY",
    "no_proxy",
    "PYTHONUTF8",
})

HARNESS_ENV_KEYS = frozenset({
    "SCIPAL_HARNESS_DSN",
    "PYTHONUTF8",
    "NO_PROXY",
    "no_proxy",
})

DEFAULT_API_URL = "http://127.0.0.1:5000"
DEFAULT_CODE_API_URL = "http://127.0.0.1:5010"


def api_url() -> str:
    """One place for the main SciPal API base URL."""
    return (
        os.environ.get("SCIPAL_API_URL")
        or os.environ.get("SCIPAL_API_BASE")
        or os.environ.get("SCIPAL_BASE_URL")
        or DEFAULT_API_URL
    ).rstrip("/")


def code_api_url() -> str:
    """One place for the independent code-rag API base URL."""
    return (os.environ.get("SCIPAL_CODE_API_URL") or DEFAULT_CODE_API_URL).rstrip("/")


def _load_env_file(keys: frozenset[str]) -> list[str]:
    path = os.environ.get("SCIPAL_API_ENV_FILE", "")
    if not path or not Path(path).exists():
        return []
    loaded: list[str] = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in keys:
            continue
        os.environ.setdefault(key, value.strip())
        loaded.append(key)
    return loaded


def load_api_env_file() -> list[str]:
    """Load only API-facing keys and return the keys that were considered."""
    return _load_env_file(API_ENV_KEYS)


def load_harness_env_file() -> list[str]:
    """Load only the dedicated Harness DSN and proxy/encoding keys."""
    return _load_env_file(HARNESS_ENV_KEYS)
