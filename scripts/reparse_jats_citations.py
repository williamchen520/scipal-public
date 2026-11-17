#!/usr/bin/env python3
"""Re-parse affected JATS XMLs to repair citation DOIs (dry-run by default)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build_db.jats_parser import parse_file


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--xml-dir", default="documents_xml")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    import psycopg

    xml_dir = Path(args.xml_dir)
    scanned = changed = missing = 0
    with psycopg.connect(args.dsn) as conn:
        query = (
            "SELECT p.paper_id,p.filename FROM papers p WHERE p.paper_id IN "
            "(SELECT DISTINCT paper_id FROM citations WHERE doi LIKE '%(%')"
        )
        papers = conn.execute(query).fetchall()
        for paper_id, filename in papers:
            if args.limit and scanned >= args.limit:
                break
            path = xml_dir / str(filename or "")
            if not path.exists():
                missing += 1
                continue
            scanned += 1
            refs = parse_file(path)["references"]
            citations = conn.execute(
                "SELECT citation_id FROM citations WHERE paper_id=%s ORDER BY ref_number",
                (paper_id,),
            ).fetchall()
            for (citation_id,), ref in zip(citations, refs):
                new_doi = (ref.get("doi") or "").strip().lower()
                if not new_doi:
                    continue
                old = conn.execute(
                    "SELECT doi FROM citations WHERE citation_id=%s", (citation_id,)
                ).fetchone()
                if old and (old[0] or "") != new_doi:
                    changed += 1
                    if args.apply:
                        conn.execute(
                            "UPDATE citations SET doi=%s WHERE citation_id=%s",
                            (new_doi, citation_id),
                        )
        if args.apply:
            conn.commit()
    print(f"papers={len(papers)} scanned={scanned} missing_xml={missing} would_update={changed} apply={args.apply}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
