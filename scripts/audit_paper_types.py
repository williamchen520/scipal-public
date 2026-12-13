#!/usr/bin/env python3
"""Report article-type coverage without mutating the database."""

from __future__ import annotations

import argparse
import os

import psycopg


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default=os.environ.get("SCIPAL_PG_OWNER_DSN", ""))
    args = parser.parse_args()
    if not args.dsn:
        raise SystemExit("SCIPAL_PG_OWNER_DSN is required")
    with psycopg.connect(args.dsn) as conn:
        rows = conn.execute(
            "SELECT paper_type, count(*) FROM papers GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    total = sum(count for _, count in rows)
    for paper_type, count in rows:
        print(f"{paper_type or '(none)'}\t{count}\t{count / total:.1%}")
    print(f"total\t{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
