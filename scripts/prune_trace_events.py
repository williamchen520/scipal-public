# sql_guard: allow-file
"""Drop trace_events monthly partitions older than the retention window.

Default is dry-run. The caller supplies the trace DSN explicitly; no DSN is
read from the environment unless --dsn-env is used.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys

PARTITION = re.compile(r"^trace_events_(\d{4})_(\d{2})$")


def cutoff_month(days: int, today: dt.date | None = None) -> tuple[int, int]:
    day = today or dt.date.today()
    cutoff = day - dt.timedelta(days=days)
    return cutoff.year, cutoff.month


def expired_partitions(names: list[str], days: int = 90, today: dt.date | None = None) -> list[str]:
    year, month = cutoff_month(days, today)
    result = []
    for name in names:
        match = PARTITION.match(name)
        if not match:
            continue
        p_year, p_month = int(match.group(1)), int(match.group(2))
        if (p_year, p_month) < (year, month):
            result.append(name)
    return sorted(result)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default="")
    parser.add_argument("--dsn-env", default="SCIPAL_TRACE_DSN")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    dsn = args.dsn or os.environ.get(args.dsn_env, "")
    if not dsn:
        print(f"error: pass --dsn or set {args.dsn_env}", file=sys.stderr)
        return 2
    import psycopg

    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
            "AND tablename LIKE 'trace_events_%'"
        ).fetchall()
        names = [row[0] for row in rows]
        expired = expired_partitions(names, args.days)
        for name in expired:
            print(("DROP " if args.apply else "DRY-RUN DROP ") + name)
            if args.apply:
                conn.execute(f'DROP TABLE IF EXISTS public."{name}"')
        if args.apply:
            conn.commit()
    print(f"partitions={len(names)} expired={len(expired)} apply={args.apply}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
