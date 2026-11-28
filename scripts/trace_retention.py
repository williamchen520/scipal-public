#!/usr/bin/env python3
"""B7 Phase 4 retention: 90d trace DB, 7d JSONL task traces."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRACE_DAYS = 90
JSONL_DAYS = 7
TRACE_JSONL = Path("logs") / "scheduler" / "tasks"


def cutoff(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def old_jsonl_files(root: Path, days: int) -> list[Path]:
    threshold = cutoff(days).timestamp()
    if not root.exists():
        return []
    return sorted(
        path for path in root.glob("*.jsonl")
        if path.is_file() and path.stat().st_mtime < threshold
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=TRACE_DAYS)
    parser.add_argument("--jsonl-days", type=int, default=JSONL_DAYS)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    dsn = os.environ.get("SCIPAL_TRACE_MAINTENANCE_DSN", "").strip()
    if not dsn:
        print(json.dumps({"ok": False, "error": "SCIPAL_TRACE_MAINTENANCE_DSN not configured"}))
        return 2
    import psycopg

    threshold = cutoff(args.days)
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        count = conn.execute(
            "SELECT count(*) FROM trace_events WHERE started_at < %s", (threshold,)
        ).fetchone()[0]
        if args.apply and count:
            conn.execute("DELETE FROM trace_events WHERE started_at < %s", (threshold,))
            conn.commit()
    files = old_jsonl_files(ROOT / TRACE_JSONL, args.jsonl_days)
    if args.apply:
        for path in files:
            path.unlink(missing_ok=True)
    result = {
        "ok": True,
        "trace_cutoff": threshold.isoformat(),
        "trace_rows": count,
        "jsonl_cutoff_days": args.jsonl_days,
        "jsonl_files": [str(path) for path in files],
        "applied": bool(args.apply),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
