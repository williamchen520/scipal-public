#!/usr/bin/env python3
"""L2.1: run one literature topic through retrieval to an evidence bundle."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def build_evidence(result: dict[str, Any], *, limit: int = 1000) -> list[dict[str, Any]]:
    evidence = []
    for row in result.get("results") or []:
        text = str(row.get("text") or "")
        if len(text) > limit:
            text = text[:limit] + "..."
        evidence.append(
            {
                "paper_id": str(row.get("paper_id") or ""),
                "para_id": str(row.get("para_id") or ""),
                "score": row.get("score"),
                "text": text,
                "section_l1": row.get("section_l1") or "",
                "section_l2": row.get("section_l2") or "",
            }
        )
    return evidence


def run_flow(
    topic: str,
    *,
    top_k: int = 5,
    search: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if search is None:
        from services.search.hybrid_search import HybridSearch

        search = HybridSearch().search
    result = search(topic, top_k=top_k)
    evidence = build_evidence(result)
    return {
        "stage": "retrieval",
        "topic": topic,
        "top_k": top_k,
        "evidence_count": len(evidence),
        "evidence": evidence,
        "next": "claim/review/artifact stages still pending under L2",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--topic",
        default="What are the main global challenges in colorectal cancer burden despite screening?",
    )
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "literature_topic_flow_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = run_flow(args.topic, top_k=args.top_k)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
