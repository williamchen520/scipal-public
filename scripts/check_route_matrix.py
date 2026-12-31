#!/usr/bin/env python3
"""Check the route/authorization matrix and its debt baseline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.export_authorization_inventory import ACTION_ALIASES  # noqa: E402

ROUTES_PATH = ROOT / "docs/architecture/generated/routes.json"
INVENTORY_PATH = ROOT / "docs/plans/authorization/authorization-inventory.csv"
POLICY_PATH = ROOT / "services/security/route_authorization.json"
SUMMARY_PATH = ROOT / "docs/plans/authorization/authorization-inventory-summary.json"
BASELINE_PATH = ROOT / "docs/security/authorization-matrix-baseline.json"
COVERAGE_BASELINE_PATH = ROOT / "docs/security/capability-route-coverage-baseline.json"
CAPABILITIES_DIR = ROOT / "contract/capabilities"
MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes"}


def _summary_count(summary: dict[str, Any], key: str) -> int:
    value = summary.get(key)
    if isinstance(value, list):
        return len(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return -1


def _read_inventory(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _coverage_digest(uncovered: set[tuple[str, str, str]]) -> str:
    lines = sorted(f"{method} {rule} {endpoint}" for method, rule, endpoint in uncovered)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _capability_coverage(
    root: Path, route_keys: set[tuple[str, str, str]]
) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    covered: set[tuple[str, str]] = set()
    directory = root / CAPABILITIES_DIR.relative_to(ROOT)
    if not directory.is_dir():
        errors.append(f"missing capability contracts directory: {CAPABILITIES_DIR.relative_to(ROOT).as_posix()}")
    else:
        for path in sorted(directory.glob("*.json")):
            try:
                payload = _read_json(path)
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"invalid capability contract {path.name}: {exc}")
                continue
            if not isinstance(payload, dict) or "routes" not in payload:
                continue
            routes = payload.get("routes")
            if not isinstance(routes, list):
                errors.append(f"{path.name}: routes must be a list")
                continue
            for item in routes:
                if (
                    not isinstance(item, dict)
                    or not str(item.get("method") or "").strip()
                    or not str(item.get("endpoint") or "").strip()
                ):
                    errors.append(f"{path.name}: invalid route entry {item!r}")
                    continue
                covered.add(
                    (
                        str(item["method"]).upper(),
                        str(item["endpoint"]).strip(),
                    )
                )
    known_pairs = {(method, endpoint) for method, _rule, endpoint in route_keys}
    for method, endpoint in sorted(covered - known_pairs):
        errors.append(
            f"capability contract references unknown route: {method} {endpoint}"
        )
    known = set(route_keys)
    valid_covered = {
        (method, rule, endpoint)
        for method, rule, endpoint in known
        if (method, endpoint) in covered
    }
    uncovered = known - valid_covered
    payload = {
        "schema": "scipal.capability_route_coverage_baseline.v1",
        "total_routes": len(known),
        "covered_routes": len(valid_covered),
        "uncovered_routes": len(uncovered),
        "uncovered_sha256": _coverage_digest(uncovered),
        "note": (
            "Legacy routes not yet mapped to a capability contract. New unmatched "
            "routes fail; update this file only when adding contract coverage or "
            "intentionally retiring routes."
        ),
    }
    return payload, errors


def check(root: Path = ROOT) -> list[str]:
    root = Path(root)
    routes_path = root / ROUTES_PATH.relative_to(ROOT)
    inventory_path = root / INVENTORY_PATH.relative_to(ROOT)
    policy_path = root / POLICY_PATH.relative_to(ROOT)
    summary_path = root / SUMMARY_PATH.relative_to(ROOT)
    baseline_path = root / BASELINE_PATH.relative_to(ROOT)
    coverage_baseline_path = root / COVERAGE_BASELINE_PATH.relative_to(ROOT)
    errors: list[str] = []
    try:
        routes = _read_json(routes_path).get("routes", [])
        inventory = _read_inventory(inventory_path)
        policy = _read_json(policy_path)
        summary = _read_json(summary_path)
        baseline = _read_json(baseline_path)
        coverage_baseline = _read_json(coverage_baseline_path)
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        return [f"cannot read route matrix files: {exc}"]

    route_keys = {
        (str(row.get("method") or "").upper(), str(row.get("rule") or ""), str(row.get("endpoint") or ""))
        for row in routes
    }
    inventory_keys = {
        (str(row.get("method") or "").upper(), str(row.get("rule") or ""), str(row.get("endpoint") or ""))
        for row in inventory
    }
    missing = route_keys - inventory_keys
    extra = inventory_keys - route_keys
    if missing:
        errors.append(f"routes not in authorization inventory: {len(missing)}")
        for key in sorted(missing)[:10]:
            errors.append(f"  missing inventory: {key}")
    if extra:
        errors.append(f"authorization inventory has stale routes: {len(extra)}")
        for key in sorted(extra)[:10]:
            errors.append(f"  stale inventory: {key}")

    mutating = {(method, endpoint) for method, _rule, endpoint in route_keys if method in MUTATING}
    policy_routes = {
        (str(item.get("method") or "").upper(), str(item.get("endpoint") or "")): (
            str(item.get("action") or ""),
            str(item.get("resource") or ""),
        )
        for item in policy.get("routes", [])
    }
    public_mutations = {
        (str(item.get("method") or "").upper(), str(item.get("endpoint") or ""), str(item.get("path") or ""))
        for item in policy.get("public_mutations", [])
    }
    route_by_key = {(method, endpoint): rule for method, rule, endpoint in route_keys}
    for method, endpoint, path in sorted(public_mutations):
        if route_by_key.get((method, endpoint)) != path:
            errors.append(
                f"public mutation does not match a route: {method} {path} ({endpoint})"
            )
    public_endpoints = {(method, endpoint) for method, endpoint, _path in public_mutations}
    unclassified = mutating - set(policy_routes) - public_endpoints
    if unclassified:
        errors.append(f"mutating routes without authorization policy: {len(unclassified)}")
        for key in sorted(unclassified)[:10]:
            errors.append(f"  unclassified: {key}")
    policy_non_mutating = set(policy_routes) - mutating
    if policy_non_mutating:
        errors.append(f"authorization policy contains non-mutating/stale routes: {len(policy_non_mutating)}")

    expected_policy: dict[tuple[str, str], tuple[str, str]] = {}
    for row in inventory:
        method = str(row.get("method") or "").upper()
        if method not in MUTATING:
            continue
        action = ACTION_ALIASES.get(str(row.get("action") or ""))
        if action is None:
            errors.append(f"unknown inventory action: {row.get('action')!r}")
            continue
        expected_policy[(method, str(row.get("endpoint") or ""))] = (
            action,
            str(row.get("resource") or ""),
        )
    if policy_routes != expected_policy:
        errors.append("route_authorization.json does not match the authorization inventory")

    high_rows = [row for row in inventory if row.get("risk") == "high"]
    high_with_neither = sum(
        1
        for row in high_rows
        if not _truthy(row.get("human_action")) and not _truthy(row.get("action_check"))
    )
    unknown_guard = sum(1 for row in inventory if row.get("guard_note") == "unknown")

    if _summary_count(summary, "total_routes") != len(routes):
        errors.append("authorization inventory summary total_routes is stale")
    if _summary_count(summary, "high_routes") != len(high_rows):
        errors.append("authorization inventory summary high_routes is stale")
    if _summary_count(summary, "high_with_neither") != high_with_neither:
        errors.append("authorization inventory summary high_with_neither is stale")
    if _summary_count(summary, "unknown_guard_routes") != unknown_guard:
        errors.append("authorization inventory summary unknown_guard_routes is stale")

    if baseline.get("schema") != "scipal.authorization_matrix_baseline.v1":
        errors.append("authorization matrix baseline has an unsupported schema")
    limits = baseline.get("max") if isinstance(baseline.get("max"), dict) else {}
    current = {
        "mutating_unclassified": len(unclassified),
        "high_with_neither": high_with_neither,
        "unknown_guard_routes": unknown_guard,
    }
    for key, value in current.items():
        allowed = int(limits.get(key, 0))
        if value > allowed:
            errors.append(
                f"authorization matrix baseline exceeded: {key} {value} > {allowed}"
            )

    coverage, coverage_errors = _capability_coverage(
        root,
        {
            (method, rule, endpoint)
            for method, rule, endpoint in route_keys
        },
    )
    errors.extend(coverage_errors)
    if coverage_baseline.get("schema") != coverage["schema"]:
        errors.append("capability route coverage baseline has an unsupported schema")
    for key in ("total_routes", "covered_routes", "uncovered_routes", "uncovered_sha256"):
        if coverage_baseline.get(key) != coverage[key]:
            errors.append(
                f"capability route coverage baseline is stale: {key} "
                f"{coverage_baseline.get(key)!r} != {coverage[key]!r}"
            )
    ratchet = coverage_baseline.get("uncovered_ratchet")
    if not isinstance(ratchet, int) or isinstance(ratchet, bool) or ratchet < 0:
        errors.append(
            "capability route coverage baseline must contain a non-negative "
            "integer uncovered_ratchet"
        )
    elif coverage["uncovered_routes"] > ratchet:
        errors.append(
            "capability route coverage ratchet exceeded: uncovered_routes "
            f"{coverage['uncovered_routes']} > uncovered_ratchet {ratchet}"
        )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate the route matrix")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument(
        "--write-coverage-baseline",
        action="store_true",
        help="rewrite docs/security/capability-route-coverage-baseline.json from current routes/contracts",
    )
    parser.add_argument(
        "--raise-uncovered-ratchet",
        action="store_true",
        help="explicitly allow the uncovered ratchet to increase after human approval",
    )
    args = parser.parse_args(argv)
    root = Path(args.root)
    if args.write_coverage_baseline:
        routes = _read_json(root / ROUTES_PATH.relative_to(ROOT)).get("routes", [])
        route_keys = {
            (
                str(row.get("method") or "").upper(),
                str(row.get("rule") or ""),
                str(row.get("endpoint") or ""),
            )
            for row in routes
        }
        coverage, coverage_errors = _capability_coverage(root, route_keys)
        if coverage_errors:
            for error in coverage_errors:
                print(f"route-matrix: {error}", file=sys.stderr)
            return 1
        path = root / COVERAGE_BASELINE_PATH.relative_to(ROOT)
        ratchet = coverage["uncovered_routes"]
        if path.is_file():
            try:
                existing = _read_json(path)
            except (OSError, json.JSONDecodeError):
                existing = None
            old_ratchet = (
                existing.get("uncovered_ratchet")
                if isinstance(existing, dict)
                else None
            )
            if isinstance(old_ratchet, int) and not isinstance(old_ratchet, bool):
                if coverage["uncovered_routes"] > old_ratchet:
                    if not args.raise_uncovered_ratchet:
                        print(
                            "route-matrix: uncovered_routes increased "
                            f"{old_ratchet} -> {coverage['uncovered_routes']}; "
                            "refusing to raise uncovered_ratchet without "
                            "--raise-uncovered-ratchet",
                            file=sys.stderr,
                        )
                        return 1
                    ratchet = coverage["uncovered_routes"]
                else:
                    # Tighten the ratchet whenever coverage improves.
                    ratchet = coverage["uncovered_routes"]
        coverage["uncovered_ratchet"] = ratchet
        path.write_text(
            json.dumps(coverage, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(
            "route-matrix: coverage baseline written "
            f"covered={coverage['covered_routes']} "
            f"uncovered={coverage['uncovered_routes']} "
            f"ratchet={coverage['uncovered_ratchet']}"
        )
        return 0
    errors = check(root)
    if errors:
        for error in errors:
            print(f"route-matrix: {error}", file=sys.stderr)
        return 1
    routes = _read_json(root / ROUTES_PATH.relative_to(ROOT)).get("routes", [])
    print(
        "route-matrix: routes=%d mutating=%d unclassified=0"
        % (
            len(routes),
            sum(1 for row in routes if str(row.get("method") or "").upper() in MUTATING),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
