#!/usr/bin/env python3
"""Offline replay/parity for retrieval traces.

This is the Lab decision layer: it never calls DB, embeddings or reranker.
Baseline replay must reproduce the trace's final order exactly.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def replay(trace: dict[str, Any]) -> list[str]:
    top_k = int((trace.get("config") or {}).get("top_k") or 0)
    pool = [row for row in trace.get("pool") or [] if row.get("rerank_score") is not None]
    ordered = sorted(
        enumerate(pool),
        key=lambda item: (-float(item[1]["rerank_score"]), item[0]),
    )
    limit = top_k if top_k > 0 else len(ordered)
    return [row["sentence_id"] for _, row in ordered[:limit]]


def parity(trace: dict[str, Any]) -> dict[str, Any]:
    expected = [row.get("sentence_id") for row in trace.get("final") or []]
    actual = replay(trace)
    return {
        "trace_id": trace.get("trace_id"),
        "ok": actual == expected,
        "expected": expected,
        "actual": actual,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", default="logs/retrieval-traces.jsonl")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in Path(args.trace).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    results = [parity(row) for row in rows]
    summary = {
        "traces": len(results),
        "parity_ok": sum(1 for row in results if row["ok"]),
        "parity_rate": round(sum(1 for row in results if row["ok"]) / len(results), 4) if results else None,
    }
    print(json.dumps(summary if not args.json else {"summary": summary, "results": results}, ensure_ascii=False, indent=2))
    return 0 if all(row["ok"] for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
