#!/usr/bin/env python3
"""Export the A0 authorization inventory matrix from the route manifest."""

from __future__ import annotations

import ast
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTES = ROOT / "docs" / "architecture" / "generated" / "routes.json"
OUT_DIR = ROOT / "docs" / "plans" / "authorization"
CSV_PATH = OUT_DIR / "authorization-inventory.csv"
SUMMARY_PATH = OUT_DIR / "authorization-inventory-summary.json"
ROUTE_POLICY_PATH = ROOT / "services" / "security" / "route_authorization.json"

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
HIGH_RESOURCES = {
    "claims", "evidence", "arbitration", "proposals", "proposal_review",
    "artifacts", "reviews", "review_projects", "review_actions", "rag_control",
    "bio", "experiments", "experiment_runs", "tenancy", "imports", "ingest",
    "plugins", "domain_packs", "agent_tasks", "tasks", "code_libraries",
    "libraries", "projects", "hypotheses", "watch", "system", "guard",
    "papers_actions", "search_downloads", "protocols", "webhooks", "audit_queue",
    "ledger",
}
ACTION_ALIASES = {
    "read": "read",
    "write": "write",
    "execute": "execute_run",
    "review": "review",
    "approve": "review",
    "import": "write",
    "delete": "write",
    "cancel": "write",
    "release": "release",
    "export": "export_data",
    "publish": "publish",
    "finalize": "finalize",
}
PUBLIC_MUTATIONS = (
    {"method": "POST", "endpoint": "tenancy.login", "path": "/api/auth/login"},
    {"method": "POST", "endpoint": "webhooks.h5_digest", "path": "/api/webhooks/h5-digest"},
    {"method": "POST", "endpoint": "_desktop_session", "path": "/api/desktop/session"},
)


def _guards() -> dict[str, set[str]]:
    guards: dict[str, set[str]] = {}
    for path in (ROOT / "routes").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        has_blueprint_guard = any(
            isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any("before_request" in ast.unparse(decorator) for decorator in item.decorator_list)
            for item in ast.walk(tree)
        )
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decorators = [ast.unparse(decorator) for decorator in node.decorator_list]
            if not any(
                token in decorator
                for decorator in decorators
                for token in (".get(", ".post(", ".put(", ".delete(", ".patch(", ".route(")
            ):
                continue
            names = {
                item.id
                for item in ast.walk(node)
                if isinstance(item, ast.Name)
            } | {
                item.attr
                for item in ast.walk(node)
                if isinstance(item, ast.Attribute)
            }
            flags = guards.setdefault(node.name, set())
            if "require_human_action" in names:
                flags.add("human_action")
            if "require_capability" in names or "authorize" in names or "can" in names:
                flags.add("action_check")
            if "resolve_workspace" in names or "context" in names:
                flags.add("workspace_scope")
            if has_blueprint_guard:
                flags.add("blueprint_guard")
    return guards


def _action(method: str, rule: str, endpoint: str) -> str:
    text = f"{rule} {endpoint}".lower()
    if method == "GET":
        return "read"
    for keyword, action in (
        ("finalize", "finalize"),
        ("publish", "publish"),
        ("release", "release"),
        ("approve", "approve"),
        ("review", "review"),
        ("import", "import"),
        ("export", "export"),
        ("download", "export"),
        ("upload", "import"),
        ("run", "execute"),
        ("execute", "execute"),
        ("dispatch", "execute"),
        ("claim", "execute"),
        ("cancel", "cancel"),
        ("retry", "execute"),
    ):
        if keyword in text:
            return action
    if method == "DELETE":
        return "delete"
    return "write"


def _risk(resource: str, method: str) -> str:
    if method in MUTATING and resource in HIGH_RESOURCES:
        return "high"
    if method in MUTATING or resource in HIGH_RESOURCES:
        return "medium"
    return "low"


def main() -> int:
    routes = json.loads(ROUTES.read_text(encoding="utf-8"))["routes"]
    guards = _guards()
    rows = []
    for route in routes:
        method = str(route.get("method") or "").upper()
        rule = str(route.get("rule") or "")
        endpoint = str(route.get("endpoint") or "")
        resource = str(route.get("blueprint") or endpoint.split(".", 1)[0] or "unknown")
        flags = guards.get(endpoint.split(".")[-1], set())
        rows.append({
            "method": method,
            "rule": rule,
            "endpoint": endpoint,
            "resource": resource,
            "action": _action(method, rule, endpoint),
            "risk": _risk(resource, method),
            "human_action": "human_action" in flags,
            "action_check": "action_check" in flags,
            "workspace_scope": "workspace_scope" in flags,
            "guard_note": "unknown" if not flags else ",".join(sorted(flags)),
        })
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    high = [row for row in rows if row["risk"] == "high"]
    summary = {
        "total_routes": len(rows),
        "risk": dict(Counter(row["risk"] for row in rows)),
        "high_routes": len(high),
        "high_with_human_action": sum(row["human_action"] for row in high),
        "high_with_action_check": sum(row["action_check"] for row in high),
        "high_with_blueprint_guard": sum("blueprint_guard" in row["guard_note"] for row in high),
        "high_with_either": sum(row["human_action"] or row["action_check"] for row in high),
        "high_with_neither": [
            {"method": row["method"], "rule": row["rule"], "endpoint": row["endpoint"]}
            for row in high
            if not row["human_action"] and not row["action_check"]
        ],
        "unknown_guard_routes": [
            {"method": row["method"], "rule": row["rule"], "endpoint": row["endpoint"]}
            for row in rows
            if row["guard_note"] == "unknown"
        ],
    }
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    policy_routes = []
    for row in rows:
        if row["method"] not in MUTATING:
            continue
        action = ACTION_ALIASES.get(row["action"])
        if action is None:
            raise ValueError(f"unknown inventory action: {row['action']}")
        policy_routes.append({
            "method": row["method"],
            "endpoint": row["endpoint"],
            "action": action,
            "resource": row["resource"],
        })
    policy_routes.sort(key=lambda item: (item["method"], item["endpoint"]))
    ROUTE_POLICY_PATH.write_text(
        json.dumps(
            {
                "schema": "scipal.route_authorization.v1",
                "routes": policy_routes,
                "public_mutations": list(PUBLIC_MUTATIONS),
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({key: value for key, value in summary.items() if key != "high_with_neither"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
