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
    "NO_PROXY",
    "no_proxy",
    "PYTHONUTF8",
})


def load_api_env_file() -> list[str]:
    """Load only API-facing keys and return the keys that were considered."""
    path = os.environ.get("SCIPAL_API_ENV_FILE", "")
    if not path or not Path(path).exists():
        return []
    loaded: list[str] = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in API_ENV_KEYS:
            continue
        os.environ.setdefault(key, value.strip())
        loaded.append(key)
    return loaded
