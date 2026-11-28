#!/usr/bin/env python3
"""S2 anchor repair: dry-run by default.

B: mark stale via claim_card_events.
A: if the exact sentence text exists under the same paper, re-anchor it.

No schema change. Writes only when --apply is passed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import psycopg

from services.db.pg_pool import core_connection
from services.evidence.anchors import attach_anchors, corpus_dsn


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _event_id(claim_id: str, evidence_id: str, action: str) -> str:
    import hashlib

    return "evt_" + hashlib.sha1(f"{claim_id}:{evidence_id}:{action}".encode()).hexdigest()[:12]


def propose(rows: list[dict], corpus_rows: dict[tuple[str, str], str]) -> list[dict]:
    proposals = []
    for row in rows:
        anchor = row.get("anchor")
        if anchor and anchor.get("status") == "complete":
            continue
        key = (str(row.get("paper_id") or ""), _norm(row.get("quote")))
        new_id = corpus_rows.get(key)
        proposals.append(
            {
                "claim_id": row.get("claim_id"),
                "evidence_id": row.get("evidence_id"),
                "paper_id": row.get("paper_id"),
                "old_node_id": row.get("node_id"),
                "new_node_id": new_id or "",
                "action": "reanchor" if new_id else "mark_stale",
            }
        )
    return proposals


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with core_connection() as pg:
        rows = [
            dict(row)
            for row in pg.execute(
                "SELECT evidence_id, claim_id, paper_id, node_id, node_type, quote "
                "FROM claim_card_evidence WHERE node_type='sentence' "
                "ORDER BY claim_id, evidence_id"
            ).fetchall()
        ]
    rows = attach_anchors(rows)
    missing = [row for row in rows if not row.get("anchor") or row["anchor"].get("status") != "complete"]
    corpus_rows: dict[tuple[str, str], str] = {}
    if missing and corpus_dsn():
        with psycopg.connect(corpus_dsn()) as corpus:
            for row in corpus.execute(
                "SELECT paper_id, sentence_id, text FROM sentences WHERE paper_id = ANY(%s)",
                (sorted({str(item.get("paper_id") or "") for item in missing}),),
            ).fetchall():
                corpus_rows[(str(row["paper_id"]), _norm(row["text"]))] = str(row["sentence_id"])
    proposals = propose(missing, corpus_rows)
    result = {
        "evidence": len(rows),
        "missing": len(missing),
        "reanchor": sum(1 for item in proposals if item["action"] == "reanchor"),
        "mark_stale": sum(1 for item in proposals if item["action"] == "mark_stale"),
        "proposals": proposals,
        "applied": False,
    }
    if args.apply and proposals:
        with core_connection() as pg:
            for item in proposals:
                if item["action"] == "mark_stale":
                    action = "anchor_stale"
                    note = f"{item['old_node_id']} -> stale: sentence missing from corpus"
                else:
                    pg.execute(
                        "UPDATE claim_card_evidence SET node_id=%s WHERE claim_id=%s AND evidence_id=%s",
                        (item["new_node_id"], item["claim_id"], item["evidence_id"]),
                    )
                    action = "anchor_repaired"
                    note = f"{item['old_node_id']} -> {item['new_node_id']}"
                pg.execute(
                    "INSERT INTO claim_card_events (event_id,claim_id,action,actor,note,created_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
                    (
                        _event_id(item["claim_id"], item["evidence_id"], action),
                        item["claim_id"],
                        action,
                        "s2-anchor-repair",
                        note,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
            pg.commit()
        result["applied"] = True
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
