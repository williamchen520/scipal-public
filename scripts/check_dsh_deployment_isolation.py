#!/usr/bin/env python3
"""Check deployment-level DSH/MCP credential isolation assumptions.

Run this in the DSH/MCP process environment. It verifies that the process does
not inherit database DSNs or the human-action token, and that a pointed-to API
env file does not contain those forbidden keys.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

FORBIDDEN_ENV = (
    "SCIPAL_CORE_DSN",
    "SCIPAL_CODE_DSN",
    "SCIPAL_PG_DSN",
    "SCIPAL_AUTH_DSN",
    "SCIPAL_TRACE_DSN",
    "SCIPAL_HUMAN_ACTION_TOKEN",
)


def _env_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        keys.add(raw.split("=", 1)[0].strip())
    return keys


def check(env: dict[str, str] | None = None) -> list[str]:
    values = os.environ if env is None else env
    issues: list[str] = []
    for key in FORBIDDEN_ENV:
        if str(values.get(key) or "").strip():
            issues.append(f"forbidden environment variable: {key}")
    env_file = str(values.get("SCIPAL_API_ENV_FILE") or "").strip()
    if env_file:
        path = Path(env_file)
        if not path.exists():
            issues.append(f"SCIPAL_API_ENV_FILE does not exist: {path}")
        else:
            for key in sorted(_env_keys(path) & set(FORBIDDEN_ENV)):
                issues.append(f"SCIPAL_API_ENV_FILE contains forbidden key: {key}")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    issues = check()
    if args.json:
        print(json.dumps({"ok": not issues, "issues": issues}, ensure_ascii=False))
    else:
        for issue in issues:
            print(f"ERROR {issue}")
        if not issues:
            print("DSH deployment isolation check: OK")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
