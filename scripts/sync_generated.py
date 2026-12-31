#!/usr/bin/env python3
"""Sync architecture artifacts, test-suite maps, and live doc counters."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TEST_COUNTER_DOCS = (
    "README.md",
    "README.zh-CN.md",
    "ARCHITECTURE.md",
    "docs/en/Architecture.md",
    "docs/架构说明.md",
    "docs/status/README.md",
    "docs/status/README.zh-CN.md",
)
DESIGN_DOC = "docs/architecture/Audit-Chain-v2-Design.md"
UNIT_COUNTER_RE = re.compile(r"\b(\d+) unit/integration tests")
TEST_OK_RE = re.compile(r"\b(\d+) tests, OK \(skipped=\d+\)")
BUDGET_RE = re.compile(r"code budget (\d+)")


def _run(name: str, command: list[str]) -> int:
    print(f"== {name} ==", flush=True)
    return subprocess.run([sys.executable, *command], cwd=ROOT).returncode


def _read_test_count() -> int:
    report = ROOT / "reports" / "test-suite-map.json"
    return int(json.loads(report.read_text(encoding="utf-8"))["default_tests"])


def _budget_lines() -> int:
    from scripts import code_budget

    config = json.loads(
        (ROOT / "docs" / "architecture" / "code-budget.json").read_text(encoding="utf-8")
    )
    return int(code_budget.collect(ROOT, config)["lines"])


def _update_text(
    text: str, test_count: int, budget: int, *, audit: bool = False,
) -> str:
    # The skipped count is a snapshot of a real run and is updated manually;
    # only the total test count and code budget are synced here.
    text = UNIT_COUNTER_RE.sub(f"{test_count} unit/integration tests", text)
    if audit:
        text = re.sub(
            r"\b\d+ tests, OK \((skipped=\d+)\)",
            lambda match: f"{test_count} tests, OK ({match.group(1)})",
            text,
        )
        text = BUDGET_RE.sub(f"code budget {budget}", text)
    return text


def _doc_errors(
    text: str,
    test_count: int,
    budget: int,
    *,
    audit: bool = False,
    unit_required: bool = True,
) -> list[str]:
    errors: list[str] = []
    unit_matches = list(UNIT_COUNTER_RE.finditer(text))
    if not unit_matches and unit_required:
        errors.append("missing unit/integration test counter")
    for match in unit_matches:
        if int(match.group(1)) != test_count:
            errors.append(f"test counter {match.group(1)} != {test_count}")
    if audit:
        ok_matches = list(TEST_OK_RE.finditer(text))
        if not ok_matches:
            errors.append("missing tests, OK counter")
        for match in ok_matches:
            if int(match.group(1)) != test_count:
                errors.append(f"tests, OK counter {match.group(1)} != {test_count}")
        budget_match = BUDGET_RE.search(text)
        if not budget_match:
            errors.append("missing code budget")
        elif int(budget_match.group(1)) != budget:
            errors.append(f"code budget {budget_match.group(1)} != {budget}")
    return errors


def _write_docs(test_count: int, budget: int) -> None:
    for rel in TEST_COUNTER_DOCS:
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        path.write_text(_update_text(text, test_count, budget), encoding="utf-8")
    path = ROOT / DESIGN_DOC
    text = path.read_text(encoding="utf-8")
    path.write_text(_update_text(text, test_count, budget, audit=True), encoding="utf-8")


def _check_docs(test_count: int, budget: int) -> int:
    errors: list[str] = []
    for rel in (*TEST_COUNTER_DOCS, DESIGN_DOC):
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"{rel}: missing file")
            continue
        text = path.read_text(encoding="utf-8")
        errors.extend(
            f"{rel}: {error}"
            for error in _doc_errors(
                text,
                test_count,
                budget,
                audit=(rel == DESIGN_DOC),
                unit_required=(rel != DESIGN_DOC),
            )
        )
    if errors:
        for error in errors:
            print(f"SYNC_DOCS_FAILED {error}")
        return 1
    return 0


def _sync(*, check: bool) -> int:
    artifact_mode = ["--check"] if check else []
    rc = _run(
        "architecture artifacts",
        ["scripts/refresh_generated_artifacts.py", *artifact_mode],
    )
    if check:
        rc = max(
            rc,
            _run(
                "test suites",
                [
                    "scripts/check_test_suites.py",
                    "--check",
                    "--no-report",
                    "--verify-report",
                ],
            ),
        )
    else:
        rc = max(
            rc,
            _run("test suites", ["scripts/check_test_suites.py", "--write"]),
        )
    if rc:
        print("SYNC_GENERATED_FAILED", file=sys.stderr)
        return 1
    test_count = _read_test_count()
    budget = _budget_lines()
    if check:
        if _check_docs(test_count, budget):
            print("SYNC_GENERATED_FAILED", file=sys.stderr)
            return 1
    else:
        _write_docs(test_count, budget)
    print(f"SYNC_GENERATED_OK tests={test_count} budget={budget}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    return _sync(check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
