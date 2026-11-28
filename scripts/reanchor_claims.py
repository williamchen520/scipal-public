#!/usr/bin/env python3
"""S2 re-anchor claim evidence by exact quote; dry-run by default."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.evidence.reanchor import repair


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    result = repair(apply=args.apply)
    print(json.dumps({
        "applied": result["applied"],
        "repaired": result["repaired"],
        "unresolved": result["unresolved"],
        "results": result["results"],
    }, ensure_ascii=False, indent=2, default=str))
