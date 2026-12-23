#!/usr/bin/env python3
"""Run the complete deterministic L2 literature flow."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from scripts import run_literature_claim_stage as claim_module  # noqa: E402
from scripts import run_literature_review_stage as review_module  # noqa: E402
from scripts import run_literature_topic_flow as topic_module  # noqa: E402


def run_end_to_end(
    topic: str,
    *,
    top_k: int = 5,
    write_files: bool = True,
) -> dict[str, Any]:
    topic_report = topic_module.run_flow(topic, top_k=top_k)
    claim = claim_module.run_claim_stage(topic_report.get("evidence") or [], topic=topic)
    review = review_module.run_review_stage(
        topic,
        claim,
        topic_report.get("evidence") or [],
    )
    if write_files and review.get("markdown_path"):
        markdown_path = Path(str(review["markdown_path"]))
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(str(review.get("markdown") or ""), encoding="utf-8")
    return {
        "ok": bool(claim.get("claim_id")) and bool(review.get("artifact_id")),
        "stage": "end_to_end",
        "topic": topic,
        "top_k": top_k,
        "retrieval": {
            "evidence_count": topic_report.get("evidence_count"),
        },
        "claim": {
            "claim_id": claim.get("claim_id"),
            "evidence_count": claim.get("evidence_count"),
        },
        "review": {
            "artifact_id": review.get("artifact_id"),
            "artifact_state": review.get("artifact_state"),
            "artifact_scope": review.get("artifact_scope"),
            "markdown_path": review.get("markdown_path"),
        },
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
        default=str(ROOT / "eval" / "results" / "literature_end_to_end_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = run_end_to_end(args.topic, top_k=args.top_k)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
