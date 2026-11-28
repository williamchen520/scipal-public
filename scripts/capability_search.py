#!/usr/bin/env python3
"""Advisory capability search (P2).

Returns manifest matches and a reuse report. It never approves or rejects work.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "capabilities" / "manifest.yaml"


def tokens(value: str) -> set[str]:
    return {item for item in re.findall(r"[a-z0-9_\-\u4e00-\u9fff]+", value.lower()) if len(item) > 1}


def _text(cap: dict[str, Any]) -> str:
    contract = cap.get("contract") or {}
    return " ".join(
        str(item)
        for item in (
            cap.get("id"), cap.get("name"), cap.get("summary"),
            json.dumps(contract, ensure_ascii=False),
            " ".join(cap.get("sdd") or []),
        )
    ).lower()


def search(query: str, *, manifest_path: Path = MANIFEST, top_k: int = 5) -> list[dict[str, Any]]:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    query_tokens = tokens(query)
    matches = []
    for cap in manifest.get("capabilities", []):
        text = _text(cap)
        hits = sorted(token for token in query_tokens if token in text)
        if not hits:
            continue
        score = len(hits) / max(1, len(query_tokens))
        if query.lower() in text:
            score += 0.5
        matches.append({
            "id": cap.get("id"),
            "name": cap.get("name"),
            "status": cap.get("status"),
            "score": round(min(score, 1.0), 3),
            "reasons": [f"matched: {token}" for token in hits[:8]],
        })
    matches.sort(key=lambda item: (-item["score"], item["id"] or ""))
    return matches[: max(1, min(top_k, 20))]


def build_report(query: str, matches: list[dict[str, Any]]) -> dict[str, Any]:
    decision = "new" if not matches else "review"
    return {
        "schema_version": 1,
        "query": query,
        "decision": decision,
        "human_confirmed": False,
        "matches": matches,
        "next": (
            "No manifest match; proceed to SDD and register the new capability."
            if not matches
            else "Review matches; choose reuse / extend / new before SDD."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    matches = search(args.query, top_k=args.top_k)
    report = build_report(args.query, matches)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"query={args.query!r} matches={len(matches)} decision={report['decision']}")
        for item in matches:
            print(f"{item['score']:.3f} {item['id']} ({item['status']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
