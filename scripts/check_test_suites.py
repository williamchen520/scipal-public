#!/usr/bin/env python3
"""T1 test-suite taxonomy: validate every test has an explicit suite."""

from __future__ import annotations

import argparse
import ast
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_SUITE = "unit-default"
MANIFEST = ROOT / "tests" / "test_suites.json"
REPORT = ROOT / "reports" / "test-suite-map.json"

SUITE_DEFINITIONS = {
    "unit-default": {
        "description": "Default local regression suite; no external service required.",
        "run_mode": "default",
        "requires_environment": [],
        "resources": ["cpu"],
    },
    "env-pg": {
        "description": "PostgreSQL or explicit proposal/test database integration.",
        "run_mode": "explicit",
        "requires_environment": ["SCIPAL_PG_DSN or SCIPAL_CORE_DSN"],
        "resources": ["postgresql"],
    },
    "env-runtime": {
        "description": "External runtime, model, or local fixture dependency.",
        "run_mode": "explicit",
        "requires_environment": ["runtime/fixture environment"],
        "resources": ["runtime"],
    },
    "env-os": {
        "description": "OS privilege or filesystem capability dependency.",
        "run_mode": "explicit",
        "requires_environment": ["OS capability"],
        "resources": ["os"],
    },
    "e2e": {
        "description": "Docker/Nextflow or browser end-to-end verification.",
        "run_mode": "explicit",
        "requires_environment": ["Docker/Nextflow or browser environment"],
        "resources": ["docker", "browser"],
    },
    "perf-eval": {
        "description": "Performance, evaluation, or long-running verification.",
        "run_mode": "explicit",
        "requires_environment": ["performance/evaluation environment"],
        "resources": ["cpu-long", "gpu-optional"],
    },
}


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
                for child in node.body:
                    if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if not child.name.startswith("test_"):
                        continue
                    test_id = f"{path.stem}.{node.name}.{child.name}"
                    entries.append({
                        "id": test_id,
                        "file": path.relative_to(ROOT).as_posix(),
                        "class": node.name,
                        "test": child.name,
                        "suite": _family(condition, test_id),
                        "condition": condition,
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
                    "suite": _family(condition, test_id),
                    "condition": condition,
                })
    return sorted(entries, key=lambda entry: entry["id"])


def _iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _discover_ids() -> set[str]:
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py")
    return {test.id() for test in _iter_tests(suite)}


def _manifest() -> dict:
    return {
        "schema": "scipal.test_suites.v1",
        "default_suite": DEFAULT_SUITE,
        "suites": SUITE_DEFINITIONS,
        "env_gated": _env_gated_entries(),
    }


def _write_manifest() -> int:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(_manifest(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"TEST_SUITES_WRITTEN {MANIFEST}")
    return _check(report=True)


def _check(*, report: bool = True, verify_report: bool = False) -> int:
    errors: list[str] = []
    if not MANIFEST.is_file():
        print(f"TEST_SUITES_FAILED missing {MANIFEST}")
        return 1
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("schema") != "scipal.test_suites.v1":
        errors.append("unsupported schema")
    if manifest.get("default_suite") != DEFAULT_SUITE:
        errors.append("default_suite must be unit-default")
    if set(manifest.get("suites", {})) != set(SUITE_DEFINITIONS):
        errors.append("suite definitions do not match canonical suite set")
    entries = _env_gated_entries()
    current = {entry["id"]: entry for entry in entries}
    recorded = manifest.get("env_gated") or []
    recorded_by_id: dict[str, dict] = {}
    for item in recorded:
        test_id = item.get("id")
        if not test_id or test_id in recorded_by_id:
            errors.append(f"duplicate/missing manifest id: {test_id}")
            continue
        recorded_by_id[test_id] = item
        if item.get("suite") not in SUITE_DEFINITIONS:
            errors.append(f"unknown suite for {test_id}: {item.get('suite')}")
    missing = sorted(set(current) - set(recorded_by_id))
    extra = sorted(set(recorded_by_id) - set(current))
    if missing:
        errors.append(f"{len(missing)} env-gated tests missing from manifest: {missing[:5]}")
    if extra:
        errors.append(f"{len(extra)} manifest tests no longer exist: {extra[:5]}")
    for test_id in sorted(set(current) & set(recorded_by_id)):
        if current[test_id]["suite"] != recorded_by_id[test_id].get("suite"):
            errors.append(f"suite mismatch for {test_id}")
    discovered = _discover_ids()
    if not discovered:
        errors.append("default suite discovery returned no tests")
    # Every discovered test is explicitly classified by the default rule; env
    # tests are also classified by their family in the manifest.
    counts = Counter(entry["suite"] for entry in entries)
    if report:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(
            json.dumps(
                {
                    "schema": "scipal.test_suite_map.v1",
                    "default_suite": DEFAULT_SUITE,
                    "default_tests": len(discovered),
                    "env_gated_decorated": len(entries),
                    "env_gated_hidden": len([entry for entry in entries if entry["id"] not in discovered]),
                    "families": dict(counts),
                    "env_gated": entries,
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
    elif verify_report:
        if not REPORT.is_file():
            errors.append(f"missing {REPORT}")
        else:
            recorded = json.loads(REPORT.read_text(encoding="utf-8"))
            if int(recorded.get("default_tests", -1)) != len(discovered):
                errors.append(
                    f"report default_tests {recorded.get('default_tests')} != {len(discovered)}"
                )
    if errors:
        for error in errors:
            print(f"TEST_SUITES_FAILED {error}")
        return 1
    print(
        "TEST_SUITES_OK "
        f"default={len(discovered)} env_gated={len(entries)} "
        f"hidden={len([entry for entry in entries if entry['id'] not in discovered])} "
        f"families={dict(counts)}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true", help="rewrite tests/test_suites.json")
    group.add_argument("--check", action="store_true", help="validate the manifest")
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument(
        "--verify-report",
        action="store_true",
        help="with --check, verify report matches discovered tests without rewriting it",
    )
    args = parser.parse_args()
    if args.write:
        return _write_manifest()
    return _check(
        report=not (args.no_report or args.verify_report),
        verify_report=args.verify_report,
    )


if __name__ == "__main__":
    raise SystemExit(main())
