#!/usr/bin/env python3
"""Worker process for the T2 test runner.

The parent process owns environment loading, locking, and result merging. This
worker discovers, filters, shards, and executes one selected test subset.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MANIFEST = ROOT / "tests" / "test_suites.json"
ENV_SUITES = {"env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval"}


def _iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _env_suites() -> dict[str, set[str]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = manifest.get("env_gated") or []
    result: dict[str, set[str]] = {}
    for entry in entries:
        result.setdefault(str(entry.get("suite") or ""), set()).add(str(entry.get("id") or ""))
    return result


def _layers() -> dict[str, str]:
    path = ROOT / "tests" / "test_layers.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("modules") or {}


def _select(suite_name: str, pattern: str, modules: str = "", layer: str = "all") -> list[unittest.TestCase]:
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern=pattern)
    tests = list(_iter_tests(suite))
    if suite_name not in {"unit", "unit-default", "all"}:
        suites = _env_suites()
        allowed = set().union(*suites.values()) if suite_name == "env" else suites.get(suite_name, set())
        tests = [test for test in tests if test.id() in allowed]
    module_filter = {item.strip() for item in str(modules or "").split(",") if item.strip()}
    if module_filter:
        tests = [test for test in tests if test.id().split(".", 1)[0] in module_filter]
    requested_layers = {item.strip() for item in str(layer or "all").split(",") if item.strip()}
    if requested_layers and requested_layers != {"all"}:
        layer_map = _layers()
        tests = [
            test for test in tests
            if layer_map.get(test.id().split(".", 1)[0], "unit") in requested_layers
        ]
    return tests


def _parse_shard(spec: str) -> tuple[int, int]:
    try:
        index_text, total_text = spec.split("/", 1)
        index, total = int(index_text), int(total_text)
    except (ValueError, AttributeError) as exc:
        raise ValueError("shard must look like INDEX/TOTAL, e.g. 1/4") from exc
    if total < 1 or index < 1 or index > total:
        raise ValueError("shard requires 1 <= INDEX <= TOTAL and TOTAL >= 1")
    return index, total


def _apply_shard(tests: list[unittest.TestCase], spec: str) -> list[unittest.TestCase]:
    if not spec:
        return tests
    index, total = _parse_shard(spec)
    ordered = sorted(tests, key=lambda test: test.id())
    return [test for offset, test in enumerate(ordered) if offset % total == index - 1]


class RecordingResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity):
        super().__init__(stream, descriptions, verbosity)
        self.statuses: dict[str, str] = {}
        self.durations: dict[str, float] = {}
        self._started: dict[str, float] = {}

    def _record(self, test: unittest.TestCase, status: str) -> None:
        self.statuses[test.id()] = status

    def startTest(self, test):
        self._started[test.id()] = time.perf_counter()
        super().startTest(test)

    def stopTest(self, test):
        started = self._started.pop(test.id(), None)
        if started is not None:
            self.durations[test.id()] = round(time.perf_counter() - started, 6)
        super().stopTest(test)

    def addSuccess(self, test):
        self._record(test, "pass")
        super().addSuccess(test)

    def addFailure(self, test, err):
        self._record(test, "fail")
        super().addFailure(test, err)

    def addError(self, test, err):
        self._record(test, "fail")
        super().addError(test, err)

    def addSkip(self, test, reason):
        self._record(test, "skip")
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, err):
        self._record(test, "pass")
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self._record(test, "fail")
        super().addUnexpectedSuccess(test)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        default="unit",
        choices=("unit", "unit-default", "all", "env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval"),
    )
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--modules", default="")
    parser.add_argument("--layer", default="all")
    parser.add_argument("--shard", default="")
    parser.add_argument("--results", required=True)
    args = parser.parse_args()

    selected = _apply_shard(_select(args.suite, args.pattern, args.modules, args.layer), args.shard)
    started = time.perf_counter()
    runner = unittest.TextTestRunner(
        stream=sys.stderr,
        verbosity=2,
        resultclass=RecordingResult,
    )
    result = runner.run(unittest.TestSuite(selected))
    duration = round(time.perf_counter() - started, 3)
    tests = [
        {
            "id": test_id,
            "status": status,
            "duration_seconds": result.durations.get(test_id),
        }
        for test_id, status in sorted(result.statuses.items())
    ]
    output = {
        "suite": args.suite,
        "pattern": args.pattern,
        "shard": args.shard or "1/1",
        "selected": len(selected),
        "tests_run": result.testsRun,
        "tests_skipped": len(result.skipped),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "duration_seconds": duration,
        "tests": tests,
    }
    Path(args.results).parent.mkdir(parents=True, exist_ok=True)
    Path(args.results).write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
