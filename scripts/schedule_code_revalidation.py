"""Scheduled code index revalidation bridge.

This is a cron/watch bridge, not a second queue. For local git repositories it
compares the current HEAD with the active snapshot commit and writes a
code_revalidations row. Remote-only sources are skipped.

Examples:
  python scripts/schedule_code_revalidation.py --dry-run
  python scripts/schedule_code_revalidation.py --once
  python scripts/schedule_code_revalidation.py --loop --interval 3600
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.code_freshness import mark_revalidation  # noqa: E402


def local_head(repo_url: str) -> str:
    value = str(repo_url or "").strip()
    if not value or "://" in value or value.startswith("git@"):
        return ""
    path = Path(value)
    if not path.exists():
        return ""
    try:
        completed = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""


def active_snapshots(conn: Any, library_ids: list[str]) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT s.library_id,s.snapshot_id,s.commit_sha,src.repo_url "
        "FROM code_rag.code_snapshots s "
        "JOIN code_rag.code_sources src ON src.source_id=s.source_id "
        "WHERE s.is_active AND (%s::text[] = '{}' OR s.library_id = ANY(%s)) "
        "ORDER BY s.library_id",
        (library_ids, library_ids),
    ).fetchall()
    return [dict(row) for row in rows]


def plan_row(
    row: dict[str, Any],
    *,
    head_fn: Callable[[str], str] = local_head,
) -> dict[str, Any]:
    head = head_fn(str(row.get("repo_url") or ""))
    if not head:
        return {
            **row,
            "status": "skipped",
            "head_sha": "",
            "reason": "remote or non-git source",
        }
    status = "fresh" if head == str(row.get("commit_sha") or "") else "stale"
    return {**row, "status": status, "head_sha": head, "reason": "local HEAD check"}


def run_once(
    conn: Any,
    *,
    library_ids: list[str],
    actor: str,
    dry_run: bool,
    head_fn: Callable[[str], str] = local_head,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for row in active_snapshots(conn, library_ids):
        plan = plan_row(row, head_fn=head_fn)
        if plan["status"] == "skipped":
            results.append(plan)
            continue
        if dry_run:
            results.append({**plan, "dry_run": True})
            continue
        mark_revalidation(
            conn,
            library_id=str(row["library_id"]),
            snapshot_id=str(row["snapshot_id"]),
            commit_sha=str(row["commit_sha"]),
            status=str(plan["status"]),
            actor=actor,
            reason=f"auto: local HEAD {plan['head_sha']}",
        )
        results.append(plan)
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dsn",
        default=os.environ.get("SCIPAL_CODE_READ_DSN", "")
        or os.environ.get("SCIPAL_CODE_DSN", ""),
    )
    parser.add_argument("--library-id", action="append", default=[])
    parser.add_argument("--actor", default="local")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval", type=int, default=3600)
    args = parser.parse_args()
    if not args.dsn:
        raise SystemExit("SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required")

    def tick() -> int:
        with psycopg.connect(args.dsn, row_factory=dict_row) as conn:
            results = run_once(
                conn,
                library_ids=args.library_id,
                actor=args.actor,
                dry_run=args.dry_run,
            )
        ok = all(item["status"] in {"fresh", "skipped"} for item in results)
        print(json.dumps({"ok": ok, "results": results}, ensure_ascii=False), flush=True)
        return 0 if ok else 1

    if args.loop:
        print(f"code revalidation started; interval={max(60, args.interval)}s", flush=True)
        while True:
            try:
                tick()
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), flush=True)
            time.sleep(max(60, args.interval))
    return tick()


if __name__ == "__main__":
    raise SystemExit(main())
