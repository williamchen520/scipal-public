"""Delete expired api_idempotency rows."""

from __future__ import annotations

import argparse

from services.db.pg_pool import core_connection


def cleanup(*, completed_days: int = 7, in_progress_hours: int = 1, dry_run: bool = False) -> dict[str, int]:
    completed_days = max(1, int(completed_days))
    in_progress_hours = max(1, int(in_progress_hours))
    with core_connection() as conn:
        completed = conn.execute(
            "SELECT count(*) AS n FROM api_idempotency "
            "WHERE status='completed' AND updated_at < now() - (%s || ' days')::interval",
            (completed_days,),
        ).fetchone()["n"]
        stale = conn.execute(
            "SELECT count(*) AS n FROM api_idempotency "
            "WHERE status='in_progress' AND created_at < now() - (%s || ' hours')::interval",
            (in_progress_hours,),
        ).fetchone()["n"]
        if not dry_run:
            conn.execute(
                "DELETE FROM api_idempotency "
                "WHERE status='completed' AND updated_at < now() - (%s || ' days')::interval",
                (completed_days,),
            )
            conn.execute(
                "DELETE FROM api_idempotency "
                "WHERE status='in_progress' AND created_at < now() - (%s || ' hours')::interval",
                (in_progress_hours,),
            )
    return {"completed": int(completed), "in_progress": int(stale), "dry_run": int(dry_run)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--completed-days", type=int, default=7)
    parser.add_argument("--in-progress-hours", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = cleanup(
        completed_days=args.completed_days,
        in_progress_hours=args.in_progress_hours,
        dry_run=args.dry_run,
    )
    print(
        f"IDEMPOTENCY_CLEANUP completed={result['completed']} "
        f"in_progress={result['in_progress']} dry_run={result['dry_run']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
