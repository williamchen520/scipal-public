#!/usr/bin/env python3
"""Install and verify the repository git hooks path."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = ".githooks"


def configured(root: Path) -> str:
    result = subprocess.run(
        ["git", "config", "--get", "core.hooksPath"],
        cwd=root, text=True, capture_output=True,
    )
    return result.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    hooks = ROOT / EXPECTED
    if not hooks.is_dir():
        print(f"missing hooks directory: {hooks}")
        return 1
    current = configured(ROOT)
    if args.check:
        if current != EXPECTED:
            print(f"hooks path is {current!r}, expected {EXPECTED!r}")
            return 1
        print(f"hooks path OK: {EXPECTED}")
        return 0
    subprocess.run(["git", "config", "core.hooksPath", EXPECTED], cwd=ROOT, check=True)
    print(f"installed hooks path: {EXPECTED}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
