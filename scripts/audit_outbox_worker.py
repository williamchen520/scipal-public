#!/usr/bin/env python3
"""Consume audit_outbox with SKIP LOCKED. No LLM handler wired yet."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.audit.outbox import claim, complete
from services.audit.regen_handler import handle


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--limit", type=int, default=1)
    args = parser.parse_args()
    jobs = claim(args.limit)
    for job in jobs:
        try:
            result = handle(job)
            complete(job["id"], status="done")
            print(f"done id={job['id']} new={result['ledger']['answer_id']}")
        except Exception as exc:  # noqa: BLE001
            complete(job["id"], status="unresolved", last_error=str(exc)[:1000])
            print(f"unresolved id={job['id']} reason={exc}")
    print(f"claimed={len(jobs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
