#!/usr/bin/env python3
"""Audit literature gold-set coverage against current-corpus targets."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "eval" / "gold"

TARGETS = {
    "human_reviewed_current_corpus": 50,
    "multi_hop_current_corpus": 20,
}


def _read(name: str) -> list[dict[str, Any]]:
    path = GOLD / name
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _counts(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts = Counter(str(row.get(key) or "unlabeled") for row in rows)
    return dict(sorted(counts.items()))


def _multi_hop(rows: list[dict[str, Any]]) -> int:
    return sum(
        1
        for row in rows
        if row.get("query_class") == "multi_hop" or row.get("category") == "multi_hop"
    )


def audit() -> dict[str, Any]:
    sources = {
        "rebuild_20.jsonl": _read("rebuild_20.jsonl"),
        "sag2_literature_compatible.jsonl": _read("sag2_literature_compatible.jsonl"),
        "sag2_literature_pool.jsonl": _read("sag2_literature_pool.jsonl"),
        "sag2_literature_reviewed.jsonl": _read("sag2_literature_reviewed.jsonl"),
    }
    current = sources["sag2_literature_compatible.jsonl"]
    current_reviewed = sum(
        1 for row in current if row.get("review_status") == "legacy_curated"
    )
    current_multi_hop = _multi_hop(current)
    current_gap = {
        "human_reviewed": max(0, TARGETS["human_reviewed_current_corpus"] - current_reviewed),
        "multi_hop": max(0, TARGETS["multi_hop_current_corpus"] - current_multi_hop),
    }
    return {
        "audit_date": "2026-12-23",
        "sources": {
            name: {
                "rows": len(rows),
                "review_status": _counts(rows, "review_status"),
                "query_class": _counts(rows, "query_class"),
                "category": _counts(rows, "category"),
                "multi_hop": _multi_hop(rows),
            }
            for name, rows in sources.items()
        },
        "current_corpus": {
            "source": "sag2_literature_compatible.jsonl",
            "rows": len(current),
            "human_reviewed": current_reviewed,
            "multi_hop": current_multi_hop,
            "auto_candidate": sum(
                1 for row in current if row.get("review_status") == "auto_candidate"
            ),
        },
        "targets": TARGETS,
        "gaps": current_gap,
        "human_review_required": current_gap["human_reviewed"] > 0
        or current_gap["multi_hop"] > 0,
        "note": (
            "Counts are a coverage audit, not a quality score. "
            "The next step is human review of current-corpus candidates."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "literature_gold_audit_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = audit()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
