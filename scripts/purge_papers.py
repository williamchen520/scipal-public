#!/usr/bin/env python3
"""Delete cached papers older than the retention window (ETH-03)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from services.db.pg_pool import main_read_connection
from services.papers.paper_store import PaperStore
from services.papers.retention import retention_days


def candidates(days: int) -> list[str]:
    pg = main_read_connection()
    try:
        rows = pg.execute(
            "SELECT paper_id FROM papers WHERE updated_at < %s ORDER BY updated_at",
            (PaperStore().retention_cutoff(days),),
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        pg.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=retention_days())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    ids = candidates(args.days)
    result = {"days": args.days, "candidates": len(ids), "deleted": 0}
    if not args.dry_run:
        store = PaperStore()
        docs = Path("documents")
        for paper_id in ids:
            filename = store.delete(paper_id)
            if filename:
                for path in (docs / filename, Path("documents_xml") / (Path(filename).stem + ".xml")):
                    if path.exists():
                        path.unlink()
            result["deleted"] += 1
    print(json.dumps(result, ensure_ascii=False) if args.json else result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
