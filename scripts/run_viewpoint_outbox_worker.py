#!/usr/bin/env python3
"""Run one viewpoint outbox event (or loop)."""
from __future__ import annotations

import argparse
import json
import time

from services.proposals.viewpoint_outbox import run_once


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--worker-id", default="viewpoint-outbox")
    parser.add_argument("--sleep", type=float, default=5.0)
    args = parser.parse_args()
    while True:
        result = run_once(args.worker_id)
        print(json.dumps(result, ensure_ascii=False, default=str))
        if args.once:
            return 0
        time.sleep(args.sleep)


if __name__ == "__main__":
    raise SystemExit(main())
