#!/usr/bin/env python3
"""T0 test-execution baseline: durations, slow tests, and env-gated inventory."""

from __future__ import annotations

import argparse
import ast
import json
import platform
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import psutil
except ImportError:  # pragma: no cover - optional observation dependency
    psutil = None


class TimingResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity):
        super().__init__(stream, descriptions, verbosity)
        self.durations: dict[str, float] = {}
        self._started: dict[str, float] = {}

    def startTest(self, test):
        self._started[test.id()] = time.perf_counter()
        super().startTest(test)

    def stopTest(self, test):
        started = self._started.pop(test.id(), None)
        if started is not None:
            self.durations[test.id()] = round(time.perf_counter() - started, 6)
        super().stopTest(test)


def _iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _family(condition: str, test_id: str) -> str:
    text = f"{condition} {test_id}".lower()
    if any(token in text for token in ("pg", "dsn", "postgres", "proposal_test_db")):
        return "env-pg"
    if "nextflow" in text:
        return "e2e"
    if "symlink" in text or "path_guard" in text:
        return "env-os"
    return "env-runtime"


def _env_gated_entries() -> list[dict]:
    entries = []
    for path in sorted((ROOT / "tests").rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decorators = [
                ast.unparse(decorator)
                for decorator in node.decorator_list
                if "env_gated(" in ast.unparse(decorator)
            ]
            if not decorators:
                continue
            condition = decorators[0]
            if isinstance(node, ast.ClassDef):
                methods = [
                    child
                    for child in node.body
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and child.name.startswith("test_")
                ]
                for method in methods:
                    test_id = f"{path.stem}.{node.name}.{method.name}"
                    entries.append({
                        "id": test_id,
                        "file": path.relative_to(ROOT).as_posix(),
                        "class": node.name,
                        "test": method.name,
                        "condition": condition,
                        "family": _family(condition, test_id),
                    })
            elif node.name.startswith("test_"):
                parent = ""
                for cls in ast.walk(tree):
                    if isinstance(cls, ast.ClassDef) and node in cls.body:
                        parent = cls.name
                        break
                test_id = f"{path.stem}.{parent}.{node.name}"
                entries.append({
                    "id": test_id,
                    "file": path.relative_to(ROOT).as_posix(),
                    "class": parent,
                    "test": node.name,
                    "condition": condition,
                    "family": _family(condition, test_id),
                })
    return entries


def _module_of(test_id: str) -> str:
    return test_id.split(".", 1)[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--output", default="reports/test-baseline.json")
    parser.add_argument("--slowest", type=int, default=50)
    args = parser.parse_args()

    env_entries = _env_gated_entries()
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern=args.pattern)
    discovered_ids = {test.id() for test in _iter_tests(suite)}
    for entry in env_entries:
        entry["active_in_default"] = entry["id"] in discovered_ids

    peak_rss = 0
    stop = threading.Event()

    def monitor() -> None:
        nonlocal peak_rss
        if psutil is None:
            return
        process = psutil.Process()
        while not stop.is_set():
            try:
                peak_rss = max(peak_rss, process.memory_info().rss)
            except (psutil.Error, OSError):
                return
            stop.wait(0.25)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    started = time.perf_counter()
    runner = unittest.TextTestRunner(
        stream=sys.stderr,
        verbosity=0,
        resultclass=TimingResult,
    )
    result = runner.run(suite)
    duration = round(time.perf_counter() - started, 3)
    stop.set()
    thread.join(timeout=1)

    tests = sorted(
        (
            {
                "id": test_id,
                "module": _module_of(test_id),
                "duration_seconds": value,
            }
            for test_id, value in result.durations.items()
        ),
        key=lambda item: item["duration_seconds"],
        reverse=True,
    )
    modules: dict[str, dict] = {}
    for item in tests:
        module = modules.setdefault(item["module"], {"tests": 0, "duration_seconds": 0.0})
        module["tests"] += 1
        module["duration_seconds"] = round(module["duration_seconds"] + item["duration_seconds"], 3)

    environment = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": None,
        "memory_total_mb": None,
    }
    if psutil is not None:
        environment["cpu_count"] = psutil.cpu_count(logical=True)
        environment["memory_total_mb"] = round(psutil.virtual_memory().total / (1024 * 1024), 1)

    report = {
        "schema": "scipal.test_baseline.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit": _git("rev-parse", "HEAD"),
        "tree": _git("rev-parse", "HEAD^{tree}"),
        "command": "python scripts/test_baseline.py",
        "pattern": args.pattern,
        "tests_run": result.testsRun,
        "tests_skipped": len(result.skipped),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "duration_seconds": duration,
        "peak_rss_mb": round(peak_rss / (1024 * 1024), 1) if peak_rss else None,
        "environment": environment,
        "slowest_tests": tests[: args.slowest],
        "slowest_modules": sorted(
            (
                {"module": name, **values}
                for name, values in modules.items()
            ),
            key=lambda item: item["duration_seconds"],
            reverse=True,
        )[: args.slowest],
        "env_gated": {
            "decorated": len(env_entries),
            "hidden_in_default": sum(not entry["active_in_default"] for entry in env_entries),
            "active_in_default": sum(entry["active_in_default"] for entry in env_entries),
            "entries": env_entries,
        },
    }
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "TEST_BASELINE "
        f"tests={report['tests_run']} skipped={report['tests_skipped']} "
        f"failures={report['failures']} errors={report['errors']} "
        f"duration={duration}s env_decorated={report['env_gated']['decorated']} "
        f"env_hidden={report['env_gated']['hidden_in_default']} output={output}"
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
