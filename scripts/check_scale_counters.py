#!/usr/bin/env python3
"""Check README/architecture scale counters against generated sources."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import code_budget  # noqa: E402


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _match(text: str, pattern: str, expected: int, label: str, errors: list[str]) -> None:
    match = re.search(pattern, text)
    if not match:
        errors.append(f"{label}: missing counter")
        return
    actual = int(match.group(1))
    if actual != expected:
        errors.append(f"{label}: {actual} != {expected}")

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-summary", default="")
    args = parser.parse_args(argv)

    routes = json.loads(_read("docs/architecture/generated/routes.json"))["routes"]
    architecture = json.loads(_read("ARCHITECTURE.json"))
    lock = json.loads(_read("deploy/migrations.lock.json"))
    manifest = yaml.safe_load(_read("docs/capabilities/manifest.yaml")) or {}
    harness = _read("mcp_server/harness_server.py")
    budget_config = json.loads(_read("docs/architecture/code-budget.json"))
    budget = code_budget.collect(ROOT, budget_config)

    actual: dict[str, int] = {
        "endpoints": len(architecture.get("api", {}).get("endpoints", [])),
        "routes": len(routes),
        "blueprints": len({item.get("blueprint", "") for item in routes}),
        "migrations": len(lock.get("migrations", [])),
        "capabilities": len(manifest.get("capabilities") or []),
        "harness_tools": len(re.findall(r"@mcp\.tool", harness)),
        "harness_resources": len(re.findall(r"@mcp\.resource", harness)),
        "budget": int(budget["lines"]),
    }
    errors: list[str] = []

    codemap = _read("codemap.md")
    _match(codemap, r"endpoint paths: (\d+)", actual["endpoints"], "codemap.md", errors)
    _match(codemap, r"migrations: (\d+)", actual["migrations"], "codemap.md", errors)
    _match(codemap, r"capabilities: (\d+)", actual["capabilities"], "codemap.md", errors)
    _match(codemap, r"harness tools: (\d+)", actual["harness_tools"], "codemap.md", errors)
    _match(codemap, r"harness resources: (\d+)", actual["harness_resources"], "codemap.md", errors)

    docs = {
        "README.md": ("endpoint", "route", "blueprint", "migration", "test"),
        "README.zh-CN.md": ("endpoint", "route", "blueprint", "migration", "test"),
        "ARCHITECTURE.md": ("route", "blueprint", "migration", "test"),
        "docs/en/Architecture.md": ("route", "blueprint", "migration", "test"),
        "docs/架构说明.md": ("endpoint", "route", "blueprint", "migration", "test"),
    }
    patterns = {
        "endpoint": r"(\d+) endpoint paths",
        "route": r"(\d+) route\+method",
        "blueprint": r"(\d+) blueprint groups",
        "migration": r"(\d+) locked migrations",
        "test": r"(\d+) unit/integration tests \(\d+ skipped\)",
    }
    expected_for = {
        "endpoint": actual["endpoints"],
        "route": actual["routes"],
        "blueprint": actual["blueprints"],
        "migration": actual["migrations"],
    }
    test_counts: set[int] = set()
    for rel, fields in docs.items():
        text = _read(rel)
        for field in fields:
            if field == "test":
                match = re.search(r"(\d+) unit/integration tests", text)
                if not match:
                    errors.append(f"{rel}: missing test counter")
                else:
                    test_counts.add(int(match.group(1)))
            else:
                _match(text, patterns[field], expected_for[field], rel, errors)

    design = _read("docs/architecture/Audit-Chain-v2-Design.md")
    design_tests = re.search(r"(\d+) tests, OK", design)
    if not design_tests:
        errors.append("docs/architecture/Audit-Chain-v2-Design.md: missing test counter")
    else:
        test_counts.add(int(design_tests.group(1)))
    _match(design, r"(\d+) locked migrations", actual["migrations"], "Audit-Chain-v2-Design.md", errors)
    _match(design, r"(\d+) route\+method", actual["routes"], "Audit-Chain-v2-Design.md", errors)
    budget_match = re.search(
        r"code budget (\d+) / warning (\d+) / limit (\d+)", design,
    )
    if not budget_match:
        errors.append("Audit-Chain-v2-Design.md: missing code budget line")
    else:
        if int(budget_match.group(1)) != actual["budget"]:
            errors.append(
                f"Audit-Chain-v2-Design.md: budget {budget_match.group(1)} != {actual['budget']}"
            )
        if int(budget_match.group(2)) != int(budget_config.get("warning", 0)):
            errors.append(
                f"Audit-Chain-v2-Design.md: warning {budget_match.group(2)} "
                f"!= {budget_config.get('warning')}"
            )
        if int(budget_match.group(3)) != int(budget_config.get("limit", 0)):
            errors.append(
                f"Audit-Chain-v2-Design.md: limit {budget_match.group(3)} "
                f"!= {budget_config.get('limit')}"
            )

    if len(test_counts) > 1:
        errors.append(f"test counters disagree across docs: {sorted(test_counts)}")
    if args.test_summary:
        summary = json.loads(Path(args.test_summary).read_text(encoding="utf-8"))
        if "tests_run" not in summary or "tests_skipped" not in summary:
            errors.append(f"{args.test_summary}: missing tests_run/tests_skipped")
        else:
            if test_counts and summary["tests_run"] not in test_counts:
                errors.append(
                    f"test counter {sorted(test_counts)} != ran {summary['tests_run']}"
                )
            # The DB-backed release run executes environment-gated tests, so its
            # skipped count intentionally differs from the default-suite snapshot
            # in the docs.  The total test count above is still checked exactly.
            if not summary.get("require_test_db"):
                for rel, fields in docs.items():
                    if "test" in fields:
                        match = re.search(
                            r"(\d+) unit/integration tests \((\d+) skipped\)", _read(rel),
                        )
                        if match and int(match.group(2)) != int(summary["tests_skipped"]):
                            errors.append(
                                f"{rel}: skipped {match.group(2)} != {summary['tests_skipped']}"
                            )

    if errors:
        for error in errors:
            print(f"ERROR {error}")
        print(f"SCALE_COUNTERS_FAILED errors={len(errors)}")
        return 1
    print(
        "SCALE_COUNTERS_OK "
        f"endpoints={actual['endpoints']} routes={actual['routes']} "
        f"migrations={actual['migrations']} budget={actual['budget']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
