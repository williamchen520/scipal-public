#!/usr/bin/env python3
"""Classify a PR diff for path-aware SDD gates."""
from __future__ import annotations

import argparse
import fnmatch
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
COLDSTART_PATHS = (
    "deploy/sql/",
    "deploy/migrations.lock.json",
    "scripts/apply_pg_migration.py",
    "scripts/migration_status.py",
    "scripts/migration_hash.py",
    "scripts/schema_migration_guard.py",
    "scripts/migrate_",
    "scripts/bootstrap_personal.py",
    "scripts/bootstrap_tenancy.py",
    "scripts/clean_machine_smoke.py",
    "scripts/export_code_graph.py",
    "scripts/export_codemap.py",
    "scripts/export_code_map.py",
    "scripts/generate_all.py",
    "scripts/check_test_suites.py",
    "scripts/check_test_layers.py",
    "plugins/data_sandbox/",
    "services/tenancy/service.py",
    "services/tenancy/pg_service.py",
    "tests/test_clean_machine_smoke.py",
)

# PRE-002 v2 initial high-risk surfaces. Keep this list intentionally narrow:
# a path change here should require human review, not because a diff is large.
RISK_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "GATE_SELF",
        (
            ".githooks/*",
            ".github/workflows/*",
            "scripts/precheck_*.py",
            "scripts/local_merge_gate.py",
            "scripts/local_ci.py",
            "scripts/run_tests*.py",
            "scripts/classify_changes.py",
            "scripts/sdd_falsify.py",
        ),
    ),
    (
        "AUTH_SECURITY",
        (
            "services/security/*",
            "services/tenancy/*",
            "services/governance/*",
            "services/user/*",
            "scripts/check_dsh_secret_exposure.py",
        ),
    ),
    (
        "DATA_SCHEMA",
        (
            "deploy/sql/*",
            "deploy/migrations.lock.json",
            "scripts/apply_pg_migration.py",
            "scripts/migration_*.py",
            "scripts/schema_migration_guard.py",
        ),
    ),
    (
        "PUBLIC_CONTRACT",
        (
            "routes/*",
            "api_server*.py",
            "mcp_server/*",
            "contract/*",
            "ARCHITECTURE.json",
            "ARCH_CONTRACT.json",
            "docs/api/openapi.json",
            "spec_exec/*",
        ),
    ),
    (
        "EXECUTION_BOUNDARY",
        (
            "scripts/code_sandbox.py",
            "scripts/sandbox_worker.py",
            "services/runtime/sandbox_client.py",
            "services/runtime/code_attestation.py",
            "services/runtime/process_job.py",
            "services/harness/*",
        ),
    ),
    (
        "DEPLOY_DEPENDENCY",
        (
            "deploy/*",
            "Dockerfile*",
            "*/Dockerfile*",
            "requirements*.txt",
            "requirements*.lock",
            "requirements-contract.txt",
        ),
    ),
)


def classify(paths: list[str]) -> dict[str, bool]:
    clean = [p.replace("\\", "/") for p in paths if p]
    architecture = any(p.startswith(ARCHITECTURE_PATHS) for p in clean)
    contract = any(p.startswith(CONTRACT_PATHS) for p in clean)
    schema = any(p.startswith(SCHEMA_PATHS) for p in clean)
    code = any(p.startswith(CODE_PATHS) for p in clean)
    coldstart_paths = [p for p in clean if p.startswith(COLDSTART_PATHS)]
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
        "coldstart_required": bool(coldstart_paths),
        "coldstart_paths": coldstart_paths,
        "paths": clean,
    }


def _clean_paths(paths: list[str]) -> list[str]:
    return sorted({str(path).replace("\\", "/") for path in paths if str(path)})


def classify_risk(paths: list[str]) -> dict[str, object]:
    """Classify a PR diff against the PRE-002 v2 high-risk surfaces."""
    matches: list[dict[str, str]] = []
    classes: set[str] = set()
    for path in _clean_paths(paths):
        for risk_class, patterns in RISK_RULES:
            for pattern in patterns:
                if fnmatch.fnmatchcase(path, pattern):
                    classes.add(risk_class)
                    matches.append({
                        "class": risk_class,
                        "path": path,
                        "pattern": pattern,
                    })
                    break
    return {
        "classes": sorted(classes),
        "matches": sorted(
            matches,
            key=lambda item: (item["class"], item["path"], item["pattern"]),
        ),
    }


def changed_modules(paths: list[str]) -> list[str]:
    """Return deterministic module buckets for review-cost reporting."""
    modules: set[str] = set()
    for path in _clean_paths(paths):
        parts = path.split("/")
        if len(parts) >= 3 and parts[0] in {"services", "plugins", "packages", "code_rag"}:
            modules.add("/".join(parts[:2]))
        elif len(parts) == 1:
            modules.add(parts[0])
        else:
            modules.add(parts[0])
    return sorted(modules)


def is_test_path(path: str) -> bool:
    """Return true for test source paths used by the v2 size breakdown."""
    norm = str(path or "").replace("\\", "/")
    if Path(norm).suffix.lower() not in {
        ".py", ".r", ".rmd", ".qmd", ".nf", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx",
    }:
        return False
    name = norm.rsplit("/", 1)[-1].lower()
    parts = norm.lower().split("/")
    return (
        norm.lower().startswith("tests/")
        or name.startswith(("test_", "test-"))
        or name.endswith(("_test.py", "_test.r", ".test.nf"))
        or ".test." in name
        or any(part in {"tests", "test", "nf-test"} for part in parts[:-1])
    )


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
            for key in (
                "docs_only", "architecture_docs", "contract_docs", "schema", "code",
                "tests_required", "coldstart_required",
            )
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
