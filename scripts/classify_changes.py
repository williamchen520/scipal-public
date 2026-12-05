#!/usr/bin/env python3
"""Classify a PR diff for path-aware SDD gates."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ARCHITECTURE_PATHS = (
    "ARCHITECTURE.json",
    "ARCH_CONTRACT.json",
    "docs/architecture/",
    "docs/decisions/ADR-",
)
CONTRACT_PATHS = ("docs/sdd/", "contract/", "spec_exec/")
SCHEMA_PATHS = ("deploy/sql/", "deploy/migrations.lock.json")
CODE_PATHS = (
    "services/",
    "routes/",
    "mcp_server/",
    "scripts/",
    "tests/",
    "packages/",
    "frontend/",
    "code_rag/",
    "build_db/",
    "plugins/",
    "bio_viz/",
    "docs_rag/",
    "data/",
    "config/",
    "api_server",
    "requirements",
    "pyproject",
    "Dockerfile",
    "deploy/",
)


def classify(paths: list[str]) -> dict[str, bool]:
    clean = [p.replace("\\", "/") for p in paths if p]
    architecture = any(p.startswith(ARCHITECTURE_PATHS) for p in clean)
    contract = any(p.startswith(CONTRACT_PATHS) for p in clean)
    schema = any(p.startswith(SCHEMA_PATHS) for p in clean)
    code = any(p.startswith(CODE_PATHS) for p in clean)
    # Reverse default: unknown paths are code, not docs. Only known docs count as docs.
    doc_paths = ("docs/", "README", "CHANGELOG", "LICENSE")
    known = architecture or contract or schema or code
    unknown = [
        p for p in clean
        if not known and not (p.startswith(doc_paths) or p.endswith(".md"))
    ]
    code = code or bool(unknown)
    docs_only = bool(clean) and not (architecture or contract or schema or code)
    return {
        "docs_only": docs_only,
        "architecture_docs": architecture,
        "contract_docs": contract,
        "schema": schema,
        "code": code,
        "tests_required": code or schema,
        "paths": clean,
    }


def _paths(base: str) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr[-500:])
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="origin/dev")
    parser.add_argument("--github-output", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = classify(_paths(args.base))
    if args.github_output:
        lines = [
            f"{key}={str(result[key]).lower()}"
            for key in ("docs_only", "architecture_docs", "contract_docs", "schema", "code", "tests_required")
        ]
        output = os.environ.get("GITHUB_OUTPUT", "")
        if output:
            with open(output, "a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
        else:
            print("\n".join(lines))
    elif args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for key, value in result.items():
            if key != "paths":
                print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
