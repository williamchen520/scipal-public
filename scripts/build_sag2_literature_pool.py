#!/usr/bin/env python3
"""Select and normalize the SAG2 literature query pool from existing gold data."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "eval" / "gold" / "seed_100.jsonl"
DEFAULT_OUTPUT = ROOT / "eval" / "gold" / "sag2_literature_pool.jsonl"


def query_class(category: str) -> str:
    value = str(category or "").strip().lower()
    if value == "multi_hop":
        return "multi_hop"
    if value == "refusal":
        return "no_answer"
    if value == "auto":
        return "auto_candidate"
    return "single_hop"


def review_status(category: str) -> str:
    return "auto_candidate" if str(category or "").strip().lower() == "auto" else "curated"


def source_label(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def build_pool(
    rows: list[dict[str, Any]],
    *,
    source_file: str = "eval/gold/seed_100.jsonl",
    id_prefix: str = "",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    seen: set[str] = set()
    pool: list[dict[str, Any]] = []
    for row in rows:
        raw_id = str(row.get("id") or "").strip()
        query_id = f"{id_prefix}{raw_id}" if raw_id else ""
        question = str(row.get("question") or "").strip()
        evidence = [str(item) for item in row.get("evidence") or [] if str(item).strip()]
        category = str(row.get("category") or "").strip()
        if not query_id or not question or (category != "refusal" and not evidence):
            raise ValueError(
                f"query {query_id or '<missing>'}: id, question and evidence are required"
            )
        if query_id in seen:
            raise ValueError(f"duplicate query id: {query_id}")
        seen.add(query_id)
        pool.append({
            **row,
            "id": query_id,
            "source_id": raw_id,
            "question": question,
            "evidence": evidence,
            "query_class": query_class(category),
            "review_status": review_status(category),
            "source_file": source_file,
        })
    summary = {
        "queries": len(pool),
        "categories": dict(sorted(Counter(str(row.get("category") or "") for row in pool).items())),
        "query_classes": dict(sorted(Counter(row["query_class"] for row in pool).items())),
        "review_statuses": dict(sorted(Counter(row["review_status"] for row in pool).items())),
    }
    return pool, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--summary", default="")
    args = parser.parse_args(argv)
    sources = [Path(item) for item in (args.source or [str(DEFAULT_SOURCE)])]
    pool: list[dict[str, Any]] = []
    for source in sources:
        loaded = [
            json.loads(line)
            for line in source.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        part, _ = build_pool(
            loaded,
            source_file=source_label(source),
            id_prefix=f"{source.stem}:" if len(sources) > 1 else "",
        )
        pool.extend(part)
    summary = {
        "queries": len(pool),
        "sources": [source.as_posix() for source in sources],
        "categories": dict(sorted(Counter(str(row.get("category") or "") for row in pool).items())),
        "query_classes": dict(sorted(Counter(row["query_class"] for row in pool).items())),
        "review_statuses": dict(sorted(Counter(row["review_status"] for row in pool).items())),
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in pool),
        encoding="utf-8",
    )
    if args.summary:
        Path(args.summary).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
