#!/usr/bin/env python3
"""Preflight check for the SciPal Harness MCP database DSN.

Checks the configured DSN, connects, verifies harness.trials and reads a trial
count. It never prints the password or the full DSN.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def read_env_key(path: Path, key: str) -> str:
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        name, value = line.split("=", 1)
        if name.strip() == key:
            return value.strip()
    return ""


def check(dsn: str, *, host: str = "") -> dict:
    if not dsn:
        return {
            "ok": False,
            "error": "dsn_missing",
            "message": "SCIPAL_HARNESS_DSN is not configured",
        }
    try:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict, make_conninfo

        params = conninfo_to_dict(dsn)
        if host:
            params["host"] = host
        result = {
            "ok": False,
            "host": host or params.get("host", ""),
            "port": params.get("port", ""),
            "database": params.get("dbname", ""),
        }
        with psycopg.connect(make_conninfo(**params), connect_timeout=6) as pg:
            identity = pg.execute(
                "SELECT current_user, current_database(), to_regclass('harness.trials')"
            ).fetchone()
            if not identity or not identity[2]:
                result.update({
                    "error": "harness_schema_missing",
                    "message": "harness.trials is not visible to this role",
                })
                return result
            count = pg.execute("SELECT count(*) FROM harness.trials").fetchone()[0]
        result.update({
            "ok": True,
            "user": str(identity[0]),
            "database": str(identity[1]),
            "harness_trials": str(identity[2]),
            "trial_count": int(count),
        })
        return result
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "error": type(exc).__name__,
            "message": str(exc)[:500],
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=os.environ.get("SCIPAL_API_ENV_FILE", ""))
    parser.add_argument("--dsn-env", default="SCIPAL_HARNESS_DSN")
    parser.add_argument("--host", default="", help="optional host override, e.g. 127.0.0.1")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    dsn = ""
    if args.env_file and Path(args.env_file).exists():
        dsn = read_env_key(Path(args.env_file), args.dsn_env)
    if not dsn:
        dsn = os.environ.get(args.dsn_env, "").strip()
    result = check(dsn, host=args.host)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result["ok"]:
        print(
            "HARNESS_DSN_OK user=%s database=%s host=%s port=%s trials=%s"
            % (
                result["user"],
                result["database"],
                result["host"],
                result["port"],
                result["trial_count"],
            )
        )
    else:
        print("HARNESS_DSN_FAILED %s: %s" % (result.get("error"), result.get("message", "")))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
