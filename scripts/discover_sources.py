#!/usr/bin/env python3
"""Discover online candidates without writing the canonical corpus."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.sources.discovery import discover
from services.sources.quarantine import QuarantineStore
from services.sources.raw_store import RawStore


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--source", action="append", default=["pubmed", "crossref"])
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--store", action="store_true")
    args = parser.parse_args()
    items = discover(args.query, sources=tuple(args.source), limit=args.limit)
    store = RawStore() if args.store else None
    quarantine = QuarantineStore() if args.store else None
    for item in items:
        print(
            f"{item.record.source}\t{item.record.source_id}\t{item.gate.decision}\t"
            f"{item.record.full_text_level}\t{item.record.title[:100]}"
        )
        if store is not None:
            store.save(item.raw)
        if quarantine is not None and item.gate.decision != "accept":
            quarantine.add(item.record, item.gate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
