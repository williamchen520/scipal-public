#!/usr/bin/env python3
"""Backfill papers.paper_type from JATS article-type attributes."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.papers.article_types import canonical_article_type


def _article_type(path: Path) -> str | None:
    root = ET.parse(str(path)).getroot()
    article = root if root.tag.rsplit("}", 1)[-1] == "article" else root.find(".//article")
    if article is None:
        return None
    return article.get("article-type") or None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", action="append", default=["documents_xml"])
    parser.add_argument("--dsn", default=os.environ.get("SCIPAL_PG_OWNER_DSN", ""))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.dsn:
        raise SystemExit("SCIPAL_PG_OWNER_DSN is required")

    mapping: dict[str, str] = {}
    for raw_dir in args.path:
        for path in Path(raw_dir).glob("*.xml"):
            article_type = _article_type(path)
            if article_type:
                mapping[path.name] = canonical_article_type(article_type)
    print(f"scanned={sum(1 for _ in mapping)} typed={len(mapping)}")

    with psycopg.connect(args.dsn) as conn:
        before = Counter(dict(conn.execute(
            "SELECT paper_type, count(*) FROM papers GROUP BY 1"
        ).fetchall()))
        updated = 0
        for filename, paper_type in mapping.items():
            row = conn.execute(
                "SELECT paper_type FROM papers WHERE filename=%s", (filename,)
            ).fetchone()
            if row is None or row[0] == paper_type:
                continue
            if not args.dry_run:
                conn.execute(
                    "UPDATE papers SET paper_type=%s WHERE filename=%s",
                    (paper_type, filename),
                )
            updated += 1
        if not args.dry_run:
            conn.commit()
        after = Counter(dict(conn.execute(
            "SELECT paper_type, count(*) FROM papers GROUP BY 1"
        ).fetchall()))
    print("before", dict(before.most_common()))
    print("updated", updated, "dry_run", args.dry_run)
    print("after", dict(after.most_common()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
