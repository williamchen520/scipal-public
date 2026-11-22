#!/usr/bin/env python3
"""S9 Phase 4 HITL decision CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.scheduler import hitl


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", required=True)
    parser.add_argument("--decision", required=True, choices=sorted(hitl.DECISIONS))
    parser.add_argument("--actor", default="human")
    parser.add_argument("--reason", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps({"dry_run": True, "task": args.task, "status": hitl.next_status(args.decision)}, ensure_ascii=False))
        raise SystemExit(0)
    print(json.dumps(hitl.decide(args.task, args.decision, actor=args.actor, reason=args.reason), ensure_ascii=False, indent=2))
