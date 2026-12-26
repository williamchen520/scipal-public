#!/usr/bin/env python3
"""T6 test history, slow-test report, and flaky-candidate reporting."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.flaky_report import flaky_candidates, load_history


def _read(path: str | Path) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _write(path: str | Path, value: dict) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _run_entry(results: dict, duration: dict) -> dict:
    tests = results.get("tests") or []
    return {
        "schema": "scipal.test_history_entry.v1",
        "commit": results.get("commit") or duration.get("commit") or "",
        "tree": results.get("tree") or duration.get("tree") or "",
        "generated_at": results.get("generated_at") or duration.get("generated_at") or "",
        "suite": results.get("suite") or duration.get("suite") or "",
        "workers": results.get("workers") or duration.get("workers"),
        "tests_run": results.get("tests_run", duration.get("tests_run", len(tests))),
        "tests_skipped": results.get("tests_skipped", duration.get("tests_skipped", 0)),
        "duration_seconds": results.get("duration_seconds", duration.get("duration_seconds", 0)),
        "failures": duration.get("failures", 0),
        "errors": duration.get("errors", 0),
        "resources": duration.get("workers_detail") or [],
        "tests": tests,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="artifacts/test-results.json")
    parser.add_argument("--duration", default="artifacts/test-duration.json")
    parser.add_argument("--history", default="reports/test-history.jsonl")
    parser.add_argument("--slow-report", default="reports/slow-tests.json")
    parser.add_argument("--flaky-report", default="reports/flaky-tests.json")
    parser.add_argument("--top", type=int, default=50)
    parser.add_argument("--write-history", action="store_true")
    parser.add_argument("--strict", action="store_true", help="return 1 when flaky candidates exist")
    args = parser.parse_args()

    results_path = ROOT / args.results
    if not results_path.is_file():
        print(f"TEST_OBSERVABILITY_FAILED missing results: {results_path}")
        return 2
    results = json.loads(results_path.read_text(encoding="utf-8"))
    duration = _read(args.duration) if (ROOT / args.duration).is_file() else {}
    entry = _run_entry(results, duration)
    history_path = ROOT / args.history
    history = load_history(history_path)
    if args.write_history:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(
            "".join(json.dumps(run, ensure_ascii=False) + "\n" for run in [*history, entry]),
            encoding="utf-8",
        )
        report_history = [*history, entry]
    else:
        report_history = [*history, entry]

    durations = [
        {
            "id": test.get("id"),
            "status": test.get("status"),
            "duration_seconds": float(test.get("duration_seconds") or 0),
        }
        for test in entry["tests"]
    ]
    durations.sort(key=lambda item: item["duration_seconds"], reverse=True)
    slow = {
        "schema": "scipal.slow_tests.v1",
        "commit": entry["commit"],
        "tests_run": entry["tests_run"],
        "top": args.top,
        "tests": durations[: args.top],
    }
    _write(args.slow_report, slow)

    candidates = flaky_candidates(report_history)
    flaky_report = {
        "schema": "scipal.flaky_report.v1",
        "runs": len(report_history),
        "candidates": candidates,
    }
    _write(args.flaky_report, flaky_report)

    print(
        f"TEST_OBSERVABILITY commit={entry['commit']} runs={len(report_history)} "
        f"slow={len(slow['tests'])} flaky={len(candidates)}"
    )
    if args.strict and candidates:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
