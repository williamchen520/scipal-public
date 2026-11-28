#!/usr/bin/env python3
"""B7 Phase 3 read-only trace query CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.observability.trace_query import query_task, query_trace


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--task")
    group.add_argument("--trace")
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()
    result = query_task(args.task, args.limit) if args.task else query_trace(args.trace, args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
