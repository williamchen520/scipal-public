#!/usr/bin/env python3
"""Compare hybrid retrieval with 1-hop/2-hop SAG2 expansion."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.retrieval_eval import http_search
from services.search.sag2_decision import LocalLLMDecisionModel
from services.search.sag2_expansion import Sag2Config
from services.search.sag2_hybrid import HybridSag2Retriever


def evidence_sentence_ids(evidence: Any) -> list[str]:
    found: list[str] = []
    for item in evidence or []:
        if not isinstance(item, dict):
            continue
        for highlight in item.get("highlight") or []:
            sentence_id = str(highlight.get("sentence_id") or "")
            if sentence_id and sentence_id not in found:
                found.append(sentence_id)
    return found


def row_metrics(expected: set[str], found: list[str], top_k: int) -> dict[str, Any]:
    found = found[:top_k]
    ranks = [index for index, sentence_id in enumerate(found) if sentence_id in expected]
    recall = len(expected.intersection(found)) / len(expected) if expected else 0.0
    mrr = 1.0 / (ranks[0] + 1) if ranks else 0.0
    gains = [1 if sentence_id in expected else 0 for sentence_id in found]
    ideal = [1] * min(len(expected), top_k)
    dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
    ideal_dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(ideal))
    return {
        "recall": round(recall, 4),
        "mrr": round(mrr, 4),
        "ndcg": round(dcg / ideal_dcg, 4) if ideal_dcg else 0.0,
        "hit_rank": ranks[0] + 1 if ranks else None,
        "returned": len(found),
        "gold": len(expected),
    }


def evaluate_system(
    gold: list[dict[str, Any]],
    search: Callable[[str], dict[str, Any]],
    *,
    top_k: int,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    refusal_total = 0
    refusal_ok = 0
    for item in gold:
        expected = set(item.get("evidence") or [])
        payload = search(str(item["question"]))
        found = evidence_sentence_ids(payload.get("evidence") if isinstance(payload, dict) else payload)
        if not expected:
            refusal_total += 1
            if not found:
                refusal_ok += 1
            rows.append({"id": item.get("id"), "refusal": True, "returned": len(found)})
            continue
        rows.append({
            "id": item.get("id"),
            "question": item.get("question"),
            **row_metrics(expected, found, top_k),
        })
    return {
        "summary": {
            "questions": len(rows) - refusal_total,
            f"recall@{top_k}": round(
                sum(row["recall"] for row in rows if "recall" in row)
                / max(1, len(rows) - refusal_total), 4,
            ),
            "mrr": round(
                sum(row["mrr"] for row in rows if "mrr" in row)
                / max(1, len(rows) - refusal_total), 4,
            ),
            f"ndcg@{top_k}": round(
                sum(row["ndcg"] for row in rows if "ndcg" in row)
                / max(1, len(rows) - refusal_total), 4,
            ),
            "refusal_total": refusal_total,
            "refusal_accuracy": round(refusal_ok / refusal_total, 4) if refusal_total else 0.0,
        },
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", default=str(ROOT / "eval" / "gold" / "sag2_literature_compatible.jsonl"))
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--initial-pool", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--decision-model", action="store_true")
    parser.add_argument("--output", default=str(ROOT / "eval" / "results" / "sag2_compare.json"))
    args = parser.parse_args(argv)
    gold = [
        json.loads(line)
        for line in Path(args.gold).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit:
        gold = gold[:args.limit]

    def search_fn(query: str, top_k: int):
        payload = http_search(query, top_k, args.base_url)
        return payload.get("evidence") or []

    systems: dict[str, Any] = {}
    baseline = evaluate_system(
        gold,
        lambda query: http_search(query, args.top_k, args.base_url),
        top_k=args.top_k,
    )
    systems["hybrid_baseline"] = baseline
    for rounds in (1, 2):
        decision_model = LocalLLMDecisionModel() if args.decision_model else None
        retriever = HybridSag2Retriever(
            search_fn,
            enabled=True,
            config=Sag2Config(
                initial_pool=args.initial_pool,
                protected_top=min(5, args.initial_pool),
                seed_count=min(10, args.initial_pool),
                activated_terms=20,
                rounds=rounds,
                final_pool=args.initial_pool,
            ),
            score_fn=decision_model,
        )
        results = evaluate_system(
            gold,
            lambda query, retriever=retriever: retriever.retrieve(
                query, top_k=args.top_k,
            ),
            top_k=args.top_k,
        )
        systems[f"hybrid_sag2_{rounds}hop"] = results
        if decision_model is not None:
            results["decision_calls"] = decision_model.calls
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({
            "config": {
                "top_k": args.top_k,
                "initial_pool": args.initial_pool,
                "rounds": [1, 2],
                "decision_model": bool(args.decision_model),
            },
            "systems": systems,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for name, result in systems.items():
        print(name, json.dumps(result["summary"], ensure_ascii=False))
    print(f"saved: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
