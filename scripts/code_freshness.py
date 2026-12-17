"""P2.1: mark and inspect code index revalidation status."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from code_rag.freshness import Revalidation, evaluate_freshness, needs_reindex  # noqa: E402


def latest_revalidation(conn, library_id: str, snapshot_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT snapshot_id,commit_sha,status,verified_at,verified_by,reason "
        "FROM code_rag.code_revalidations "
        "WHERE library_id=%s AND snapshot_id=%s ORDER BY verified_at DESC LIMIT 1",
        (library_id, snapshot_id),
    ).fetchone()
    return dict(row) if row else None


def mark_revalidation(
    conn,
    *,
    library_id: str,
    snapshot_id: str,
    commit_sha: str,
    status: str,
    actor: str,
    reason: str,
) -> dict[str, Any]:
    if status not in {"fresh", "stale"}:
        raise ValueError("status must be fresh or stale")
    conn.execute(
        "INSERT INTO code_rag.code_revalidations "
        "(library_id,snapshot_id,commit_sha,status,verified_by,reason) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (library_id, snapshot_id, commit_sha, status, actor, reason),
    )
    conn.commit()
    return {
        "library_id": library_id, "snapshot_id": snapshot_id,
        "commit_sha": commit_sha, "status": status, "actor": actor,
    }


def status_rows(
    conn,
    library_ids: list[str],
    *,
    max_age_days: float,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT library_id,snapshot_id,commit_sha FROM code_rag.code_snapshots "
        "WHERE is_active AND (%s::text[] = '{}' OR library_id = ANY(%s)) "
        "ORDER BY library_id",
        (library_ids, library_ids),
    ).fetchall()
    now = now or datetime.now(timezone.utc)
    results = []
    for row in rows:
        row = dict(row)
        latest = latest_revalidation(
            conn, str(row["library_id"]), str(row["snapshot_id"]),
        )
        status = evaluate_freshness(
            snapshot_id=str(row["snapshot_id"]),
            commit_sha=str(row["commit_sha"]),
            latest=latest,
            now=now,
            max_age_days=max_age_days,
        )
        results.append({
            **row,
            "freshness": status,
            "verified_at": (latest or {}).get("verified_at"),
            "needs_reindex": needs_reindex(status),
        })
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dsn",
        default=os.environ.get("SCIPAL_CODE_READ_DSN", "")
        or os.environ.get("SCIPAL_CODE_DSN", ""),
    )
    parser.add_argument("--library-id", action="append", default=[])
    parser.add_argument("--snapshot-id", default="")
    parser.add_argument("--mark-verified", action="store_true")
    parser.add_argument("--mark-stale", action="store_true")
    parser.add_argument("--actor", default="local")
    parser.add_argument("--reason", default="")
    parser.add_argument("--max-age-days", type=float, default=30)
    args = parser.parse_args()
    if not args.dsn:
        raise SystemExit("SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required")
    with psycopg.connect(args.dsn, row_factory=dict_row) as conn:
        if args.mark_verified or args.mark_stale:
            if not args.library_id:
                raise SystemExit("--library-id is required for mark operations")
            status = "fresh" if args.mark_verified else "stale"
            marked = []
            for library_id in args.library_id:
                snapshot_id = args.snapshot_id
                if not snapshot_id:
                    row = conn.execute(
                        "SELECT snapshot_id,commit_sha FROM code_rag.code_snapshots "
                        "WHERE library_id=%s AND is_active LIMIT 1",
                        (library_id,),
                    ).fetchone()
                    if not row:
                        raise SystemExit(f"no active snapshot for {library_id}")
                    snapshot_id, commit_sha = str(row["snapshot_id"]), str(row["commit_sha"])
                else:
                    row = conn.execute(
                        "SELECT commit_sha FROM code_rag.code_snapshots "
                        "WHERE library_id=%s AND snapshot_id=%s",
                        (library_id, snapshot_id),
                    ).fetchone()
                    if not row:
                        raise SystemExit(f"snapshot not found: {library_id}/{snapshot_id}")
                    commit_sha = str(row["commit_sha"])
                marked.append(mark_revalidation(
                    conn, library_id=library_id, snapshot_id=snapshot_id,
                    commit_sha=commit_sha, status=status, actor=args.actor,
                    reason=args.reason,
                ))
            print(json.dumps({"marked": marked}, ensure_ascii=False, indent=2))
            return 0
        results = status_rows(
            conn, args.library_id, max_age_days=args.max_age_days,
        )
    print(json.dumps({"libraries": results}, ensure_ascii=False, indent=2))
    return 1 if any(item["needs_reindex"] for item in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
