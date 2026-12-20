#!/usr/bin/env python3
"""Sweep expired parameter memory in a PostgreSQL-backed deployment."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.runtime.parameter_memory import ParameterMemoryRegistry  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--actor", default="memory-sweeper")
    args = parser.parse_args(argv)
    records = ParameterMemoryRegistry().sweep_expired(
        actor=args.actor, limit=args.limit,
    )
    print(json.dumps({
        "count": len(records),
        "expired": [
            {
                "workspace_id": record.get("workspace_id"),
                "memory_id": record.get("memory_id"),
                "expires_at": record.get("expires_at"),
            }
            for record in records
        ],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
