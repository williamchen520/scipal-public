#!/usr/bin/env python3
"""Choose test layers for a PR, tag/release, or high-risk change."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.classify_changes import classify


def _paths(base: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-500:])
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/dev")
    parser.add_argument("--coldstart", action="store_true")
    parser.add_argument("--github-output", action="store_true")
    args = parser.parse_args()
    classification = classify(_paths(args.base))
    tag = os.environ.get("GITHUB_REF_TYPE", "") == "tag"
    coldstart = bool(args.coldstart or classification.get("coldstart_required") or tag)
    run_tests = bool(classification.get("tests_required") or coldstart)
    layers = ["unit", "integration", "smoke_fast"]
    if coldstart:
        layers.append("coldstart_smoke")
    result = {
        "run_tests": run_tests,
        "coldstart_required": coldstart,
        "layers": ",".join(layers) if run_tests else "",
        "tag": tag,
        "classification": classification,
    }
    if args.github_output:
        output = os.environ.get("GITHUB_OUTPUT", "")
        lines = [
            f"run_tests={str(result['run_tests']).lower()}",
            f"coldstart_required={str(result['coldstart_required']).lower()}",
            f"layers={result['layers']}",
        ]
        if output:
            with open(output, "a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
        else:
            print("\n".join(lines))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
