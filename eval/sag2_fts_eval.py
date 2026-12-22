#!/usr/bin/env python3
"""Evaluate the PostgreSQL lexical baseline for SAG2 literature queries."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_SENTENCE_SUFFIX = re.compile(r"_sent_\d+$")


def paragraph_ids(evidence: list[str]) -> set[str]:
    return {_SENTENCE_SUFFIX.sub("", item) for item in evidence if item}


def metrics(expected: set[str], hits: list[str], top_k: int) -> dict[str, Any]:
    hits = hits[:top_k]
    ranks = [index for index, item in enumerate(hits) if item in expected]
    recall = len(expected.intersection(hits)) / len(expected) if expected else 0.0
    mrr = 1.0 / (ranks[0] + 1) if ranks else 0.0
    gains = [1 if item in expected else 0 for item in hits]
    ideal = [1] * min(len(expected), top_k)
    dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
    ideal_dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(ideal))
    ndcg = dcg / ideal_dcg if ideal_dcg else 0.0
    return {
        "recall": round(recall, 4),
        "mrr": round(mrr, 4),
        "ndcg": round(ndcg, 4),
        "hit_rank": ranks[0] + 1 if ranks else None,
        "returned": len(hits),
    }


def fts_search(conn: Any, query: str, top_k: int) -> list[str]:
    rows = conn.execute(
        """
        SELECT p.para_id
        FROM paragraphs p
        WHERE p.search_vector @@ websearch_to_tsquery('english', %s)
        ORDER BY ts_rank_cd(p.search_vector, websearch_to_tsquery('english', %s)) DESC,
                 p.para_id
        LIMIT %s
        """,
        (query, query, top_k),
    ).fetchall()
    return [row[0] for row in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", default=str(ROOT / "eval" / "gold" / "sag2_literature_compatible.jsonl"))
    parser.add_argument("--pg-dsn", default="")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--output", default=str(ROOT / "eval" / "results" / "sag2_baseline_fts.json"))
    args = parser.parse_args(argv)
    gold = [
        json.loads(line)
        for line in Path(args.gold).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    import os
    import psycopg

    dsn = args.pg_dsn or os.environ.get("SCIPAL_PG_CORPUS_DSN", "")
    if not dsn:
        raise SystemExit("missing --pg-dsn or SCIPAL_PG_CORPUS_DSN")
    conn = psycopg.connect(dsn)
    rows: list[dict[str, Any]] = []
    for item in gold:
        expected = paragraph_ids(item.get("evidence") or [])
        if not expected:
            continue
        hits = fts_search(conn, str(item["question"]), args.top_k)
        row = {
            "id": item.get("id"),
            "question": item.get("question"),
            "gold_paras": len(expected),
            **metrics(expected, hits, args.top_k),
        }
        rows.append(row)
        print(f"[{row['id']}] recall={row['recall']} mrr={row['mrr']}", flush=True)
    conn.close()
    count = len(rows)
    summary = {
        "questions": count,
        f"recall@{args.top_k}": round(sum(row["recall"] for row in rows) / count, 4) if count else 0.0,
        "mrr": round(sum(row["mrr"] for row in rows) / count, 4) if count else 0.0,
        f"ndcg@{args.top_k}": round(sum(row["ndcg"] for row in rows) / count, 4) if count else 0.0,
        "backend": "pg_fts_rank_cd",
        "unit": "paragraph",
        "rerank": False,
        "corpus": "scipal_rebuild",
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"saved: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
