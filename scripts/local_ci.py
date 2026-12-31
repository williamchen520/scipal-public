#!/usr/bin/env python3
"""Local CI entry point mirroring the fast architecture and test gates."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CHECKS = (
    ("migrations", ["scripts/migration_status.py", "--check"]),
    ("governance exceptions", ["scripts/check_governance_exceptions.py"]),
    ("architecture", ["scripts/validate_arch.py"]),
    ("generated artifacts", ["scripts/generate_all.py", "--check"]),
    ("code graph", ["scripts/export_code_graph.py", "--check"]),
    ("openapi", ["scripts/export_openapi.py", "--check"]),
    ("generated sync", ["scripts/sync_generated.py", "--check"]),
    ("test layers", ["scripts/check_test_layers.py", "--check"]),
    ("import boundaries", ["scripts/check_import_boundaries.py", "--strict"]),
    ("frontend boundary", ["scripts/check_frontend_boundary.py"]),
    ("boundary map", ["scripts/check_boundaries.py", "--strict"]),
    ("dsh secret exposure", ["scripts/check_dsh_secret_exposure.py"]),
    ("spec compile", ["scripts/spec_compile.py", "--check"]),
    ("capability contracts", ["scripts/check_contract_trace.py", "--check"]),
    ("route matrix", ["scripts/check_route_matrix.py", "--check"]),
    ("code budget", ["scripts/code_budget.py", "--strict"]),
)


def _run(name: str, command: list[str]) -> bool:
    print(f"== {name} ==", flush=True)
    proc = subprocess.run([sys.executable, *command], cwd=ROOT)
    return proc.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--with-archify", action="store_true")
    parser.add_argument("--env-file", default="")
    parser.add_argument("--require-test-db", action="store_true")
    parser.add_argument("--output", default="artifacts/local-ci-tests.json")
    parser.add_argument("--results", default="artifacts/local-ci-results.json")
    args = parser.parse_args(argv)

    failed: list[str] = []
    for name, command in CHECKS:
        if not _run(name, command):
            failed.append(name)
    if args.with_archify:
        if not _run("archify pilot", ["scripts/check_archify.py", "--json"]):
            failed.append("archify pilot")
    if not args.skip_tests:
        test_command = [
            "scripts/run_tests.py",
            "--output", args.output,
            "--results", args.results,
        ]
        if args.env_file:
            test_command.extend(["--env-file", args.env_file])
        if args.require_test_db:
            test_command.append("--require-test-db")
        if not _run("unit tests", test_command):
            failed.append("unit tests")
        if not _run(
            "scale counters",
            ["scripts/check_scale_counters.py", "--test-summary", args.output],
        ):
            failed.append("scale counters")
        if not _run(
            "test observability",
            [
                "scripts/test_observability.py",
                "--results",
                args.results,
                "--duration",
                args.output,
                "--write-history",
            ],
        ):
            failed.append("test observability")
    elif not _run("scale counters", ["scripts/check_scale_counters.py"]):
        failed.append("scale counters")

    if failed:
        print("LOCAL_CI_FAILED " + ",".join(failed))
        return 1
    print("LOCAL_CI_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
