#!/usr/bin/env python3
"""S4 read-only evidence summary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.evidence.aggregator import summarize_claims


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--claim")
    args = parser.parse_args()
    data = summarize_claims()
    if args.claim:
        data = {"claims": [row for row in data["claims"] if row["claim_id"] == args.claim]}
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
