"""Schedule hypothesis_collect tasks from active hypotheses.

This is the watch/cron bridge, not a second queue: it creates rows in the
existing agent_tasks table through the existing HTTP API.

Examples:
  python scripts/schedule_hypothesis_collect.py --once --dry-run
  python scripts/schedule_hypothesis_collect.py --once
  python scripts/schedule_hypothesis_collect.py --loop --interval 3600
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection


def latest_active_queries(limit: int = 100) -> list[dict[str, Any]]:
    """Latest query per active hypothesis. Old queries are not replayed."""
    with core_connection() as pg:
        rows = pg.execute(
            """
            SELECT h.hypothesis_id, h.title, q.query_id, q.query_text
            FROM hypotheses h
            JOIN hypothesis_queries q ON q.hypothesis_id = h.hypothesis_id
            WHERE h.lifecycle_status = 'active'
              AND q.created_at = (
                SELECT max(q2.created_at) FROM hypothesis_queries q2
                WHERE q2.hypothesis_id = h.hypothesis_id
              )
            ORDER BY h.updated_at DESC
            LIMIT %s
            """,
            (max(1, min(limit, 500)),),
        ).fetchall()
    return [dict(row) for row in rows]


def idempotency_key(query_id: str, bucket_seconds: int) -> str:
    bucket = int(datetime.now(timezone.utc).timestamp()) // max(60, bucket_seconds)
    return f"hypothesis_collect:{query_id}:{bucket}"


def create_task(row: dict[str, Any], bucket_seconds: int, base_url: str, token: str) -> dict[str, Any]:
    payload = {
        "mode": "research",
        "type": "hypothesis_collect",
        "idempotency_key": idempotency_key(str(row["query_id"]), bucket_seconds),
        "input": {
            "hypothesis_id": str(row["hypothesis_id"]),
            "query": str(row["query_text"]),
            "limit": 8,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/agent-tasks",
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-SCIPAL-Internal-Token": token,
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def run_once(*, bucket_seconds: int, base_url: str, token: str, limit: int, dry_run: bool) -> list[dict[str, Any]]:
    rows = latest_active_queries(limit)
    results: list[dict[str, Any]] = []
    for row in rows:
        if dry_run:
            results.append({
                "hypothesis_id": row["hypothesis_id"],
                "query_id": row["query_id"],
                "query_text": row["query_text"],
                "idempotency_key": idempotency_key(str(row["query_id"]), bucket_seconds),
                "dry_run": True,
            })
            continue
        try:
            created = create_task(row, bucket_seconds, base_url, token)
            results.append({
                "hypothesis_id": row["hypothesis_id"],
                "query_id": row["query_id"],
                "task_id": created.get("task_id"),
                "status": created.get("status"),
            })
        except Exception as exc:  # noqa: BLE001
            results.append({
                "hypothesis_id": row["hypothesis_id"],
                "query_id": row["query_id"],
                "error": f"{type(exc).__name__}: {exc}"[:300],
            })
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval", type=int, default=3600)
    parser.add_argument("--bucket-seconds", type=int, default=3600)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--base-url", default=os.environ.get("SCIPAL_BASE_URL", "http://127.0.0.1:5000"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
    if not args.dry_run and not token:
        print(json.dumps({"ok": False, "error": "SCIPAL_INTERNAL_TOKEN required"}))
        return 2

    def tick() -> int:
        results = run_once(
            bucket_seconds=args.bucket_seconds,
            base_url=args.base_url,
            token=token,
            limit=args.limit,
            dry_run=args.dry_run,
        )
        print(json.dumps({"ok": all("error" not in item for item in results), "results": results}, ensure_ascii=False), flush=True)
        return 0 if all("error" not in item for item in results) else 1

    if args.loop:
        print(f"hypothesis watch started; interval={max(60, args.interval)}s", flush=True)
        while True:
            try:
                tick()
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), flush=True)
            time.sleep(max(60, args.interval))
    return tick()


if __name__ == "__main__":
    raise SystemExit(main())
