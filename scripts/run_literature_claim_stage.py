#!/usr/bin/env python3
"""L2.2: turn a retrieved evidence bundle into a draft claim with evidence."""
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


def _sentence_for_para(para_id: str) -> dict[str, Any] | None:
    from services.db.pg_pool import corpus_connection

    pg = corpus_connection()
    try:
        row = pg.execute(
            "SELECT sentence_id, para_id, paper_id, text FROM sentences "
            "WHERE para_id = %s ORDER BY sentence_id LIMIT 1",
            (para_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        pg.close()


def run_claim_stage(evidence: list[dict[str, Any]], *, topic: str) -> dict[str, Any]:
    from services.claims import pg_write
    from services.claims.service import create_claim

    claim_text = (
        "Current literature links colorectal cancer burden to aging, "
        "health-system access gaps, and modifiable risk factors."
    )
    claim_id = create_claim(
        data={
            "workspace_id": "ws_default",
            "title": "L2 literature claim: CRC burden",
            "claim_text": claim_text,
            "claim_type": "empirical",
            "status": "draft",
            "scope": "working",
            "confidence": 0.5,
            "qualifiers": {"topic": topic, "stage": "literature_topic_flow"},
        },
        actor="human",
    )
    attached: list[dict[str, Any]] = []
    for item in evidence:
        sentence = _sentence_for_para(str(item.get("para_id") or ""))
        if not sentence:
            continue
        result = pg_write.add_evidence(
            claim_id,
            str(sentence["sentence_id"]),
            "supports",
            rationale="retrieved by L2.1 topic flow",
            strength=0.5,
            actor="human",
        )
        attached.append(
            {
                "sentence_id": sentence["sentence_id"],
                "paper_id": sentence.get("paper_id"),
                "para_id": sentence.get("para_id"),
                "evidence_count": len(result.get("evidence") or []),
            }
        )
    return {
        "stage": "claim",
        "topic": topic,
        "claim_id": claim_id,
        "claim_text": claim_text,
        "evidence_count": len(attached),
        "evidence": attached,
        "next": "review/artifact stages still pending under L2",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        default=str(ROOT / "eval" / "results" / "literature_topic_flow_2026-12-23.json"),
    )
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "literature_claim_stage_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    source = json.loads(Path(args.input).read_text(encoding="utf-8"))
    report = run_claim_stage(source.get("evidence") or [], topic=str(source.get("topic") or ""))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
