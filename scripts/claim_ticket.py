#!/usr/bin/env python3
"""Arbitration CLI. Writes only with --apply."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.arbitration.service import ArbitrationService, positions_for_claim
from services.claims import pg_read


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--claim")
    parser.add_argument("--action", choices=sorted(["open", "reviewing", "accept_main", "accept_side", "reject_rerun", "disputed"]))
    parser.add_argument("--actor", default="human")
    parser.add_argument("--reason", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    service = ArbitrationService()
    if args.list:
        cases = [
            {
                "case_id": case.case_id,
                "subject_type": case.subject.subject_type,
                "subject_id": case.subject.subject_id,
                "state": service.store.state(case.case_id),
                "opened_at": case.opened_at,
            }
            for case in service.list_cases()
        ]
        print(json.dumps(cases, ensure_ascii=False, indent=2))
        return 0
    if not args.claim or not args.action:
        print("--claim and --action are required unless --list", file=sys.stderr)
        return 2
    if not args.apply:
        print(json.dumps({"claim_id": args.claim, "action": args.action, "applied": False}, ensure_ascii=False, indent=2))
        return 0
    claim = pg_read.get_claim(args.claim)
    if not claim:
        print("claim not found", file=sys.stderr)
        return 1
    if args.action == "open":
        case = service.ensure_claim_case(
            args.claim,
            positions_for_claim(claim),
            actor=args.actor,
            reason=args.reason,
        )
        result = {"case_id": case.case_id, "state": "pending", "applied": True}
    else:
        decision = service.transition_claim(args.claim, args.action, actor=args.actor, reason=args.reason)
        result = {"case_id": decision.case_id, "state": decision.state, "applied": True}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
