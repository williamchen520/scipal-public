"""Report flaky tests from per-test result history.

History is JSONL: {"commit": "...", "tests": [{"id": "...", "status": "pass|fail|skip"}]}.
A test is a candidate when its last three results contain both pass and fail.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_FLIPS = 3


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def flaky_candidates(history: list[dict], window: int = MIN_FLIPS) -> list[dict]:
    statuses: dict[str, list[str]] = {}
    for run in history:
        for test in run.get("tests") or []:
            statuses.setdefault(test["id"], []).append(test.get("status", "skip"))
    result = []
    for test_id, values in sorted(statuses.items()):
        recent = values[-window:]
        if "pass" in recent and "fail" in recent:
            result.append({"id": test_id, "recent": recent})
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="reports/test-history.jsonl")
    parser.add_argument("--results", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    path = ROOT / args.history
    history = load_history(path)
    if args.results:
        current = json.loads((ROOT / args.results).read_text(encoding="utf-8"))
        history.append({"commit": args.commit, "tests": current.get("tests") or []})
    candidates = flaky_candidates(history)
    for item in candidates:
        print(f"FLAKY {item['id']} recent={item['recent']}")
    print(f"flaky: runs={len(history)} candidates={len(candidates)}")
    if args.write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "".join(json.dumps(run, ensure_ascii=False) + "\n" for run in history),
            encoding="utf-8",
        )
    return 1 if args.strict and candidates else 0


if __name__ == "__main__":
    sys.exit(main())
