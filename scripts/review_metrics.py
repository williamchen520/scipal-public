#!/usr/bin/env python3
"""Summarize review metrics JSONL."""

from __future__ import annotations

import json
import statistics
from pathlib import Path


def main() -> int:
    path = Path(__import__("os").environ.get("SCIPAL_REVIEW_METRICS_PATH", "artifacts/review-metrics.jsonl"))
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    generated = [row for row in rows if row.get("decision") == "generated"]
    rates = [float((row.get("stats") or {}).get("pass_rate") or 0.0) for row in generated]
    print(f"rows={len(rows)} generated={len(generated)} refused={len(rows) - len(generated)}")
    if rates:
        print(f"pass_rate min={min(rates):.3f} median={statistics.median(rates):.3f} max={max(rates):.3f}")
    for row in rows:
        print(row.get("decision"), round(float((row.get("stats") or {}).get("pass_rate") or 0.0), 3), row.get("topic"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
