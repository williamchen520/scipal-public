#!/usr/bin/env python3
"""CLI wrapper for the durable stepwise Scanpy worker."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.runtime.scanpy_worker import main


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--worker", default="")
    parser.add_argument("--poll", type=float, default=2.0)
    args = parser.parse_args()
    raise SystemExit(main(once=args.once, worker=args.worker, poll=args.poll))
