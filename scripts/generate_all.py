"""P5: one deterministic command for every generated artifact."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    ("routes", "scripts/export_routes.py"),
    ("codemap", "scripts/export_codemap.py"),
    ("code-map", "scripts/export_code_map.py"),
    ("code-graph", "scripts/export_code_graph.py"),
    ("spec", "scripts/spec_compile.py"),
    ("checklist", "scripts/emit_checklist.py"),
]


def run(mode: str) -> int:
    for label, script in STEPS:
        flag = "--write" if mode == "write" else "--check"
        result = subprocess.run(
            [sys.executable, str(ROOT / script), flag],
            cwd=str(ROOT),
        )
        if result.returncode != 0:
            print(f"generate_all: {label} failed ({flag})", file=sys.stderr)
            return result.returncode
    print(f"generate_all: {mode} OK ({len(STEPS)} artifacts)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return run("write" if args.write else "check")


if __name__ == "__main__":
    raise SystemExit(main())
