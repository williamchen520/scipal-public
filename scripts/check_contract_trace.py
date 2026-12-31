#!/usr/bin/env python3
"""Validate capability contracts and their implementation/test bindings."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CAPABILITIES_REL = Path("contract/capabilities")
SCHEMA_VERSION = 1
REQUIRED_FIELDS = (
    "schema_version",
    "id",
    "title",
    "owner",
    "status",
    "identities",
    "entrypoints",
    "resources",
    "actions",
    "invariants",
    "non_goals",
    "defaults",
    "migration",
)
LIST_FIELDS = ("identities", "entrypoints", "resources", "actions")
STATUSES = frozenset({"active", "draft", "deprecated"})
ID_RE = re.compile(r"^[a-z][a-z0-9_.-]*$")
CLAUSE_RE = re.compile(r"^[A-Z][A-Z0-9_]*-\d{3}$")
TEST_REF_RE = re.compile(
    r"^tests/[A-Za-z0-9_./-]+\.py::[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$"
)
TEST_SUITES_REL = Path("tests/test_suites.json")
ROUTES_REL = Path("docs/architecture/generated/routes.json")
ROUTE_EVIDENCE_BASELINE_REL = Path(
    "docs/security/contract-route-evidence-baseline.json"
)
ROUTE_EVIDENCE_SCHEMA = "scipal.contract_route_evidence_baseline.v1"
_AST_CACHE: dict[Path, ast.Module | None] = {}


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _load_contracts(
    root: Path,
) -> tuple[list[tuple[Path, dict[str, Any]]], list[str]]:
    directory = root / CAPABILITIES_REL
    if not directory.is_dir():
        return [], [f"missing directory: {CAPABILITIES_REL.as_posix()}"]
    files = sorted(directory.glob("*.json"))
    if not files:
        return [], ["no capability contracts found"]
    contracts: list[tuple[Path, dict[str, Any]]] = []
    errors: list[str] = []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{_rel(root, path)}: invalid JSON: {exc}")
            continue
        if not isinstance(data, dict):
            errors.append(f"{_rel(root, path)}: contract must be a JSON object")
            continue
        contracts.append((path, data))
    return contracts, errors


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(
    value: Any,
    *,
    where: str,
    field: str,
    errors: list[str],
) -> bool:
    if (
        not isinstance(value, list)
        or not value
        or not all(_nonempty_string(item) for item in value)
    ):
        errors.append(f"{where}: {field} must be a non-empty list of strings")
        return False
    return True


def _ast_for(path: Path) -> ast.Module | None:
    if path in _AST_CACHE:
        return _AST_CACHE[path]
    try:
        tree: ast.Module | None = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        tree = None
    _AST_CACHE[path] = tree
    return tree


def _check_test_ref(root: Path, ref: Any, where: str, errors: list[str]) -> None:
    if not isinstance(ref, str) or not TEST_REF_RE.match(ref):
        errors.append(
            f"{where}: test ref must be tests/<file>.py::Class.test_name or ::test_name"
        )
        return
    if not Path(ref.split("::", 1)[0]).name.startswith("test_"):
        errors.append(f"{where}: test file name must start with test_: {ref}")
        return
    file_part, test_part = ref.split("::", 1)
    path = root / file_part
    if not path.is_file():
        errors.append(f"{where}: test file not found: {file_part}")
        return
    tree = _ast_for(path)
    if tree is None:
        errors.append(f"{where}: cannot parse test file: {file_part}")
        return
    name = test_part.rsplit(".", 1)[-1]
    if not name.startswith("test_"):
        errors.append(f"{where}: test ref must point to a test_* method: {ref}")
        return
    if "." in test_part:
        class_name, method_name = test_part.split(".", 1)
        class_node = next(
            (
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == class_name
            ),
            None,
        )
        if class_node is None:
            errors.append(f"{where}: test class not found: {ref}")
            return
        found = any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == method_name
            for node in class_node.body
        )
        if not found:
            errors.append(f"{where}: test method not found: {ref}")
        return
    found = any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == test_part
        for node in tree.body
    )
    if not found:
        errors.append(f"{where}: test function not found: {ref}")


def _check_implementation(
    root: Path, value: Any, where: str, errors: list[str]
) -> None:
    paths = [value] if isinstance(value, str) else value
    if (
        not isinstance(paths, list)
        or not paths
        or not all(_nonempty_string(item) for item in paths)
    ):
        errors.append(f"{where}: implementation must be a path or list of paths")
        return
    for rel in paths:
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts:
            errors.append(f"{where}: implementation path must stay in repo: {rel}")
            continue
        if not (root / path).is_file():
            errors.append(f"{where}: implementation file not found: {rel}")


def _test_ref_parts(ref: Any) -> tuple[str, str, str] | None:
    if not isinstance(ref, str) or "::" not in ref:
        return None
    file_part, test_part = ref.split("::", 1)
    if "." in test_part:
        class_name, method_name = test_part.split(".", 1)
    else:
        class_name, method_name = "", test_part
    return file_part, class_name, method_name


def _load_env_gated(
    root: Path,
) -> tuple[set[tuple[str, str, str]], list[str]]:
    path = root / TEST_SUITES_REL
    if not path.is_file():
        return set(), []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return set(), [f"tests/test_suites.json: invalid JSON: {exc}"]
    entries = payload.get("env_gated") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        return set(), ["tests/test_suites.json: env_gated must be a list"]
    gated: set[tuple[str, str, str]] = set()
    for entry in entries:
        if isinstance(entry, dict):
            gated.add(
                (
                    str(entry.get("file") or ""),
                    str(entry.get("class") or ""),
                    str(entry.get("test") or ""),
                )
            )
    return gated, []


def _load_route_rules(root: Path) -> dict[tuple[str, str], str] | None:
    path = root / ROUTES_REL
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    rows = payload.get("routes") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return None
    rules: dict[tuple[str, str], str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        method = str(row.get("method") or "").upper()
        endpoint = str(row.get("endpoint") or "").strip()
        rule = str(row.get("rule") or "")
        if method and endpoint and rule:
            rules[(method, endpoint)] = rule
    return rules


def _route_path_strings(root: Path, ref: str) -> set[str]:
    parts = _test_ref_parts(ref)
    if parts is None:
        return set()
    file_part, class_name, method_name = parts
    tree = _ast_for(root / file_part)
    if tree is None:
        return set()
    nodes: list[ast.AST] = tree.body
    if class_name:
        class_node = next(
            (
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == class_name
            ),
            None,
        )
        if class_node is None:
            return set()
        nodes = class_node.body
    function_node = next(
        (
            node
            for node in nodes
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == method_name
        ),
        None,
    )
    if function_node is None:
        return set()
    strings: set[str] = set()
    for node in ast.walk(function_node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.add(node.value)
        elif isinstance(node, ast.JoinedStr):
            parts_out: list[str] = []
            for value in node.values:
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    parts_out.append(value.value)
                elif isinstance(value, ast.FormattedValue):
                    parts_out.append("{}")
            strings.add("".join(parts_out))
    return strings


def _route_pattern(rule: str) -> re.Pattern[str]:
    parts = re.split(r"(<[^>]+>)", rule)
    body = "".join(
        "[^/]+"
        if part.startswith("<") and part.endswith(">")
        else re.escape(part)
        for part in parts
    )
    return re.compile("^" + body + r"(?:\?.*)?$")


def _route_evidence_missing(
    root: Path, contracts: list[tuple[Path, dict[str, Any]]]
) -> list[dict[str, str]]:
    rules = _load_route_rules(root)
    if not rules:
        return []
    string_cache: dict[str, set[str]] = {}
    missing: list[dict[str, str]] = []
    for _path, payload in contracts:
        routes = payload.get("routes")
        if not isinstance(routes, list):
            continue
        refs = [
            ref
            for invariant in (payload.get("invariants") or [])
            if isinstance(invariant, dict)
            for ref in (invariant.get("tests") or [])
            if isinstance(ref, str)
        ]
        for item in routes:
            if not isinstance(item, dict):
                continue
            method = str(item.get("method") or "").upper()
            endpoint = str(item.get("endpoint") or "").strip()
            rule = rules.get((method, endpoint))
            if not rule:
                continue
            pattern = _route_pattern(rule)
            found = False
            for ref in refs:
                if ref not in string_cache:
                    string_cache[ref] = _route_path_strings(root, ref)
                if any(pattern.match(text) for text in string_cache[ref]):
                    found = True
                    break
            if not found:
                missing.append(
                    {
                        "contract": str(payload.get("id") or ""),
                        "method": method,
                        "rule": rule,
                    }
                )
    missing.sort(key=lambda item: (item["contract"], item["rule"], item["method"]))
    return missing


def _evidence_digest(missing: list[dict[str, str]]) -> str:
    lines = sorted(
        f"{item.get('contract', '')} {item.get('method', '')} {item.get('rule', '')}"
        for item in missing
    )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _load_route_evidence_baseline(
    root: Path,
) -> tuple[set[tuple[str, str, str]], list[str]]:
    path = root / ROUTE_EVIDENCE_BASELINE_REL
    if not path.is_file():
        return set(), []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return set(), [
            f"docs/security/contract-route-evidence-baseline.json: invalid JSON: {exc}"
        ]
    errors: list[str] = []
    if not isinstance(payload, dict) or payload.get("schema") != ROUTE_EVIDENCE_SCHEMA:
        errors.append(
            "docs/security/contract-route-evidence-baseline.json: unsupported schema"
        )
        return set(), errors
    rows = payload.get("missing_routes")
    if not isinstance(rows, list):
        errors.append(
            "docs/security/contract-route-evidence-baseline.json: missing_routes must be a list"
        )
        return set(), errors
    normalized: list[dict[str, str]] = []
    baseline: set[tuple[str, str, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            errors.append(
                "docs/security/contract-route-evidence-baseline.json: invalid missing_routes entry"
            )
            continue
        item = {
            "contract": str(row.get("contract") or ""),
            "method": str(row.get("method") or "").upper(),
            "rule": str(row.get("rule") or ""),
        }
        normalized.append(item)
        baseline.add((item["contract"], item["method"], item["rule"]))
    if payload.get("missing_sha256") != _evidence_digest(normalized):
        errors.append(
            "docs/security/contract-route-evidence-baseline.json: missing_sha256 is stale"
        )
    return baseline, errors


def check(root: Path = ROOT) -> list[str]:
    root = Path(root)
    contracts, errors = _load_contracts(root)
    env_gated, gated_errors = _load_env_gated(root)
    errors.extend(gated_errors)
    seen_ids: set[str] = set()
    seen_clauses: set[str] = set()
    for path, payload in contracts:
        rel = _rel(root, path)
        if payload.get("schema_version") != SCHEMA_VERSION:
            errors.append(f"{rel}: schema_version must be {SCHEMA_VERSION}")
        for field in REQUIRED_FIELDS:
            if field not in payload:
                errors.append(f"{rel}: missing required field: {field}")
        contract_id = payload.get("id")
        if not isinstance(contract_id, str) or not ID_RE.match(contract_id):
            errors.append(f"{rel}: id must match {ID_RE.pattern}")
        elif contract_id in seen_ids:
            errors.append(f"{rel}: duplicate capability id: {contract_id}")
        else:
            seen_ids.add(contract_id)
        for field in ("title", "owner"):
            if not _nonempty_string(payload.get(field)):
                errors.append(f"{rel}: {field} must be a non-empty string")
        if payload.get("status") not in STATUSES:
            errors.append(f"{rel}: status must be one of {sorted(STATUSES)}")
        for field in LIST_FIELDS:
            if field in payload:
                _string_list(payload.get(field), where=rel, field=field, errors=errors)
        if "non_goals" in payload:
            _string_list(
                payload.get("non_goals"), where=rel, field="non_goals", errors=errors
            )
        if "defaults" in payload and not isinstance(payload.get("defaults"), dict):
            errors.append(f"{rel}: defaults must be an object")
        invariants = payload.get("invariants")
        if not isinstance(invariants, list) or not invariants:
            errors.append(f"{rel}: invariants must be a non-empty list")
            continue
        for index, invariant in enumerate(invariants):
            if not isinstance(invariant, dict):
                errors.append(f"{rel}: invariants[{index}] must be an object")
                continue
            clause_id = invariant.get("id")
            label = clause_id if isinstance(clause_id, str) and clause_id else str(index)
            where = f"{rel}[{label}]"
            for field in ("id", "statement", "denial", "implementation", "tests"):
                if field not in invariant:
                    errors.append(f"{where}: missing required field: {field}")
            if not isinstance(clause_id, str) or not CLAUSE_RE.match(clause_id):
                errors.append(
                    f"{where}: invariant id must match {CLAUSE_RE.pattern}"
                )
            elif clause_id in seen_clauses:
                errors.append(f"{where}: duplicate invariant id: {clause_id}")
            else:
                seen_clauses.add(clause_id)
            for field in ("statement", "denial"):
                if not _nonempty_string(invariant.get(field)):
                    errors.append(f"{where}: {field} must be a non-empty string")
            if "implementation" in invariant:
                _check_implementation(
                    root, invariant.get("implementation"), where, errors
                )
            tests = invariant.get("tests")
            if not isinstance(tests, list) or not tests:
                errors.append(f"{where}: tests must be a non-empty list")
                continue
            for ref in tests:
                _check_test_ref(root, ref, where, errors)
                parts = _test_ref_parts(ref)
                if parts is not None and parts in env_gated:
                    errors.append(
                        f"{where}: bound test is env-gated (not in default suite): {ref}"
                    )
    missing = _route_evidence_missing(root, contracts)
    baseline, baseline_errors = _load_route_evidence_baseline(root)
    errors.extend(baseline_errors)
    if missing:
        if not (root / ROUTE_EVIDENCE_BASELINE_REL).is_file():
            errors.append(
                "docs/security/contract-route-evidence-baseline.json: missing baseline for route evidence gaps"
            )
        for item in missing:
            if (
                item["contract"],
                item["method"],
                item["rule"],
            ) not in baseline:
                errors.append(
                    "route evidence missing: "
                    f"{item['contract']} {item['method']} {item['rule']} "
                    "(no bound test references this path)"
                )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate capability contracts (default behaviour)",
    )
    parser.add_argument(
        "--write-evidence-baseline",
        action="store_true",
        help="rewrite the route evidence baseline from current contracts/tests",
    )
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)
    root = Path(args.root)
    if args.write_evidence_baseline:
        contracts, errors = _load_contracts(root)
        if errors:
            for error in errors:
                print(f"contract-trace: {error}", file=sys.stderr)
            return 1
        missing = _route_evidence_missing(root, contracts)
        payload = {
            "schema": ROUTE_EVIDENCE_SCHEMA,
            "missing_routes": missing,
            "missing_sha256": _evidence_digest(missing),
            "note": (
                "Known routes whose bound tests do not directly reference the route path. "
                "New entries are accepted only by rewriting this baseline; prefer adding a "
                "bound test that exercises the route."
            ),
        }
        path = root / ROUTE_EVIDENCE_BASELINE_REL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"contract-trace: route evidence baseline written gaps={len(missing)}")
        return 0
    errors = check(root)
    if errors:
        for error in errors:
            print(f"contract-trace: {error}", file=sys.stderr)
        return 1
    contracts, _ = _load_contracts(root)
    clauses = sum(len(item.get("invariants") or []) for _, item in contracts)
    bindings = sum(
        len(invariant.get("tests") or [])
        for _, item in contracts
        for invariant in (item.get("invariants") or [])
        if isinstance(invariant, dict)
    )
    print(
        f"contract-trace: {len(contracts)} capabilities, "
        f"{clauses} invariants, {bindings} test bindings"
    )
    missing = _route_evidence_missing(root, contracts)
    baseline, _ = _load_route_evidence_baseline(root)
    print(
        f"contract-trace: route evidence gaps={len(missing)} "
        f"(baseline={len(baseline)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
