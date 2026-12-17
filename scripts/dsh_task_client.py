#!/usr/bin/env python3
"""S9 Phase 5 CLI for SciPal Orchestrator tasks.

DSH may invoke this CLI as a build-time tool; it is not a runtime dependency.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.scheduler.client import AgentTaskClient


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--mode", default="research")
    parser.add_argument("--type", default="paper_analysis")
    parser.add_argument("--input", default="{}")
    parser.add_argument("--idempotency-key", default="")
    parser.add_argument("--task")
    parser.add_argument("--cancel", action="store_true")
    parser.add_argument("--decision")
    parser.add_argument("--actor", default="human")
    parser.add_argument("--reason", default="")
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    client = AgentTaskClient(args.base_url)
    if args.create:
        result = client.create(
            mode=args.mode,
            type=args.type,
            input=json.loads(args.input),
            idempotency_key=args.idempotency_key,
        )
    elif args.task and args.cancel:
        result = client.cancel(args.task)
    elif args.task and args.decision:
        result = client.decide(args.task, args.decision, actor=args.actor, reason=args.reason)
    elif args.task and args.wait:
        result = client.wait(args.task)
    elif args.task:
        result = client.get(args.task)
    else:
        parser.error("choose --create or --task")
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
