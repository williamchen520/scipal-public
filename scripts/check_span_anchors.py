#!/usr/bin/env python3
"""S2 read-only span-anchor audit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection
from services.evidence.anchors import attach_anchors


def summarize(rows: list[dict]) -> dict:
    total = len(rows)
    missing = [row for row in rows if not row.get("anchor") or row["anchor"].get("status") != "complete"]
    return {
        "evidence": total,
        "missing": len(missing),
        "missing_ids": [row.get("node_id") for row in missing[:50]],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    with core_connection() as pg:
        rows = [
            dict(row)
            for row in pg.execute(
                "SELECT node_id, node_type, claim_id, paper_id FROM claim_card_evidence "
                "WHERE node_type='sentence' ORDER BY claim_id, evidence_id"
            ).fetchall()
        ]
    rows = attach_anchors(rows)
    result = summarize(rows)
    print(json.dumps(result, ensure_ascii=False))
    if args.strict and result["missing"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
