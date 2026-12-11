#!/usr/bin/env python3
"""P3 cron: check Crossref/OpenAlex retraction flags for papers with a DOI."""

from __future__ import annotations

import argparse
import json
import sqlite3

from config.settings import DATABASE_PATH
from services.db.pg_pool import main_read_connection
from services.trust.retraction import check_doi, flag_paper


def candidates(limit: int) -> list[dict]:
    pg = main_read_connection()
    try:
        rows = pg.execute(
            "SELECT paper_id, doi FROM papers "
            "WHERE coalesce(doi,'') <> '' AND retracted = false "
            "ORDER BY updated_at NULLS FIRST LIMIT %s",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = candidates(args.limit)
    flagged = 0
    for row in rows:
        flags = check_doi(str(row.get("doi") or ""))
        if not flags:
            continue
        flagged += 1
        if not args.dry_run:
            conn = sqlite3.connect(str(DATABASE_PATH))
            try:
                flag_paper(conn, str(row["paper_id"]), flags)
            finally:
                conn.close()
    result = {"checked": len(rows), "flagged": flagged, "dry_run": args.dry_run}
    print(json.dumps(result, ensure_ascii=False) if args.json else result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
