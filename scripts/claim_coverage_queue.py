#!/usr/bin/env python3
"""Read-only claim coverage queue: anchor gaps, snapshots, and formal gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from services.claims import pg_read
from services.claims.disposition import get_disposition
from services.claims.service import formal_gate
from services.evidence.anchors import attach_anchors
from services.evidence.reanchor import find_candidates


def build_row(claim: dict) -> dict:
    evidence = attach_anchors(list(claim.get("evidence") or []))
    missing = []
    for item in evidence:
        anchor = item.get("anchor") or {}
        if anchor.get("status") == "complete":
            continue
        candidates = find_candidates(
            str(item.get("paper_id") or ""),
            str(item.get("quote") or ""),
        )
        missing.append({
            "evidence_id": item.get("evidence_id"),
            "relation": item.get("relation"),
            "paper_id": item.get("paper_id"),
            "candidates": [
                {"sentence_id": c.get("sentence_id"), "text": (c.get("text") or "")[:160]}
                for c in candidates
            ],
        })
    try:
        gate = formal_gate(str(claim.get("claim_id") or ""))
    except ValueError:
        gate = {"ok": False, "checks": {"error": "formal gate unavailable"}}
    return {
        "claim_id": claim.get("claim_id"),
        "scope": claim.get("scope"),
        "status": claim.get("status"),
        "evidence_count": len(evidence),
        "missing_anchor": len(missing),
        "snapshot_count": sum(1 for item in evidence if item.get("corpus_snapshot_id")),
        "formal_gate": gate.get("ok"),
        "checks": gate.get("checks"),
        "disposition": get_disposition(str(claim.get("claim_id") or "")),
        "missing": missing,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="reports/claim-coverage-queue.json")
    args = parser.parse_args()
    rows = []
    for item in pg_read.list_claims(100):
        claim = pg_read.get_claim(str(item.get("claim_id") or ""))
        if claim:
            rows.append(build_row(claim))
    report = {
        "claims": len(rows),
        "full_chain": sum(1 for row in rows if row["formal_gate"]),
        "with_missing_anchor": sum(1 for row in rows if row["missing_anchor"]),
        "with_missing_snapshot": sum(1 for row in rows if row["snapshot_count"] < row["evidence_count"]),
        "queue": rows,
    }
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("claims", "full_chain", "with_missing_anchor", "with_missing_snapshot")}, ensure_ascii=False))
    print(f"report={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
