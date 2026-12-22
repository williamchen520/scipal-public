#!/usr/bin/env python3
"""Map legacy SAG2 literature gold IDs to the current corpus ID schema."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "eval" / "gold" / "seed_100.jsonl"
DEFAULT_OUTPUT = ROOT / "eval" / "gold" / "sag2_literature_compatible.jsonl"

_PAPER = re.compile(r"^(?:paper_)?(PMC\d+)")
_EVIDENCE = re.compile(
    r"^(?:para_)?(paper_PMC\d+)(?:_[0-9a-f]+)?(?:_xml)?_"
    r"(?:para_)?(\d+)_(sent_\d+)$"
)


def normalize_paper_id(value: str) -> str:
    match = _PAPER.match(str(value or "").strip())
    return f"paper_{match.group(1)}" if match else str(value or "").strip()


def normalize_evidence_id(value: str) -> str:
    text = str(value or "").strip()
    match = _EVIDENCE.match(text)
    if not match:
        return text
    return f"{match.group(1)}_para_{match.group(2)}_{match.group(3)}"


def map_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mapped: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["paper_ids"] = [
            normalize_paper_id(value)
            for value in row.get("paper_ids") or []
        ]
        item["evidence"] = [
            normalize_evidence_id(value)
            for value in row.get("evidence") or []
        ]
        item["original_evidence"] = list(row.get("evidence") or [])
        item["review_status"] = (
            "auto_candidate"
            if str(row.get("category") or "").strip().lower() == "auto"
            else "legacy_curated"
        )
        mapped.append(item)
    return mapped


def filter_present(
    rows: list[dict[str, Any]],
    exists: Callable[[str], bool],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    kept: list[dict[str, Any]] = []
    dropped = 0
    for row in rows:
        evidence = row.get("evidence") or []
        if not evidence:
            kept.append(row)
            continue
        if all(exists(str(item)) for item in evidence):
            kept.append(row)
        else:
            dropped += 1
    return kept, {"mapped": len(rows), "kept": len(kept), "dropped": dropped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--summary", default="")
    parser.add_argument("--pg-dsn", default="")
    args = parser.parse_args(argv)
    rows = [
        json.loads(line)
        for line in Path(args.source).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    mapped = map_rows(rows)
    stats: dict[str, Any] = {"source": args.source, "rows": len(mapped)}
    if args.pg_dsn:
        import psycopg

        conn = psycopg.connect(args.pg_dsn)
        try:
            def exists(sentence_id: str) -> bool:
                return bool(conn.execute(
                    "SELECT 1 FROM sentences WHERE sentence_id=%s",
                    (sentence_id,),
                ).fetchone())

            mapped, counts = filter_present(mapped, exists)
            stats.update(counts)
        finally:
            conn.close()
    stats["categories"] = dict(sorted(Counter(
        str(row.get("category") or "") for row in mapped
    ).items()))
    stats["review_statuses"] = dict(sorted(Counter(
        str(row.get("review_status") or "legacy_gold") for row in mapped
    ).items()))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in mapped),
        encoding="utf-8",
    )
    if args.summary:
        Path(args.summary).write_text(
            json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
