#!/usr/bin/env python3
"""Fail-fast PostgreSQL preflight for Windows launchers and local runs."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

DSN_ENV_NAMES = ("SCIPAL_CORE_DSN", "SCIPAL_PG_DSN")


def check_postgres(*, env=None, connect=None) -> tuple[bool, str]:
    """Check that a PostgreSQL DSN is configured and reachable."""
    values = os.environ if env is None else env
    if str(values.get("SCIPAL_SKIP_PG_PREFLIGHT", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return True, "PostgreSQL preflight skipped (SCIPAL_SKIP_PG_PREFLIGHT enabled)"
    name = next(
        (key for key in DSN_ENV_NAMES if str(values.get(key, "")).strip()),
        None,
    )
    if name is None:
        return (
            False,
            "PostgreSQL is not configured: set SCIPAL_CORE_DSN (preferred) or "
            "SCIPAL_PG_DSN in .env. Copy .env.example and fill in the PostgreSQL DSN.",
        )
    dsn = str(values[name]).strip()
    try:
        import psycopg

        connector = connect or psycopg.connect
        with connector(dsn, connect_timeout=5) as connection:
            connection.execute("SELECT 1")
    except Exception as exc:  # noqa: BLE001 - no DSN details in user-facing errors
        return (
            False,
            f"PostgreSQL preflight failed via {name} ({type(exc).__name__}). "
            "Check that PostgreSQL is running, the DSN is correct, and the database exists.",
        )
    return True, f"PostgreSQL preflight OK via {name}"


def main() -> int:
    load_dotenv(dotenv_path=ROOT / ".env", override=False)
    ok, message = check_postgres()
    print(("[OK] " if ok else "[ERROR] ") + message)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
