#!/usr/bin/env python3
"""S3 ticket CLI. Writes only with --apply."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.review import tickets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--claim")
    parser.add_argument("--action", choices=sorted(tickets.TICKET_ACTIONS))
    parser.add_argument("--actor", default="human")
    parser.add_argument("--reason", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.list:
        print(json.dumps(tickets.list_tickets(), ensure_ascii=False, indent=2))
        return 0
    if not args.claim or not args.action:
        print("--claim and --action are required unless --list", file=sys.stderr)
        return 2
    result = tickets.transition(args.claim, args.action, actor=args.actor, reason=args.reason, apply=args.apply)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
