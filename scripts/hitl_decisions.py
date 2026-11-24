#!/usr/bin/env python3
"""Read append-only HITL decision history for one task."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.scheduler.hitl import list_decisions


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    print(json.dumps(list_decisions(args.task), ensure_ascii=False, indent=2, default=str))
