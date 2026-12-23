#!/usr/bin/env python3
"""Build a human review worksheet from current-corpus literature candidates."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "eval" / "gold" / "sag2_literature_compatible.jsonl"


def build_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    worksheet = []
    for row in rows:
        source_status = str(row.get("review_status") or "unlabeled")
        out = dict(row)
        out["source_review_status"] = source_status
        out["review_status"] = (
            "needs_confirmation"
            if source_status == "legacy_curated"
            else "needs_review"
        )
        out["review_decision"] = ""
        out["review_notes"] = ""
        out["reviewed_by"] = ""
        out["reviewed_at"] = ""
        worksheet.append(out)
    return worksheet


def build_worksheet() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in SOURCE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    worksheet = build_rows(rows)
    counts = Counter(row["review_status"] for row in worksheet)
    multi_hop = sum(
        1
        for row in worksheet
        if row.get("query_class") == "multi_hop" or row.get("category") == "multi_hop"
    )
    summary = {
        "worksheet_date": "2026-12-23",
        "source": "eval/gold/sag2_literature_compatible.jsonl",
        "rows": len(worksheet),
        "review_status": dict(sorted(counts.items())),
        "multi_hop": multi_hop,
        "human_reviewed": 0,
        "note": (
            "Blank review fields are intentional. This file does not create "
            "human labels or claim that any row is reviewed."
        ),
    }
    return worksheet, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "gold" / "current_corpus_review_worksheet.jsonl"),
    )
    parser.add_argument(
        "--summary",
        default=str(ROOT / "eval" / "results" / "literature_review_worksheet_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    worksheet, summary = build_worksheet()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in worksheet),
        encoding="utf-8",
    )
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
