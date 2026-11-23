"""Read-only schema parity guard for shared public/tenant tables.

The tenant pilot routes claim writes to lib_ws_default. A column added only to
public is a real write failure, so this check makes the drift visible.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import psycopg

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Tenant copies carry workspace_id; public single-workspace tables do not.
TENANT_ONLY_ALLOWED = {"workspace_id"}


def compare_columns(
    public: dict[str, set[str]],
    tenant: dict[str, set[str]],
    tenant_only_allowed: set[str] | None = None,
) -> dict[str, Any]:
    allowed = tenant_only_allowed or TENANT_ONLY_ALLOWED
    issues: list[dict[str, Any]] = []
    checked = 0
    for table in sorted(set(public) & set(tenant)):
        checked += 1
        missing_in_tenant = sorted(public[table] - tenant[table])
        tenant_extra = sorted(tenant[table] - public[table] - allowed)
        if missing_in_tenant or tenant_extra:
            issues.append({
                "table": table,
                "missing_in_tenant": missing_in_tenant,
                "unexpected_tenant_extra": tenant_extra,
            })
    return {"checked_tables": checked, "issues": issues, "ok": not issues}


def load_columns(dsn: str, schemas: tuple[str, ...], prefix: str) -> dict[str, dict[str, set[str]]]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT table_schema, table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = ANY(%s) AND table_name LIKE %s",
            (list(schemas), prefix + "%"),
        ).fetchall()
    result: dict[str, dict[str, set[str]]] = {schema: {} for schema in schemas}
    for schema, table, column in rows:
        result.setdefault(str(schema), {}).setdefault(str(table), set()).add(str(column))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default=os.environ.get("SCIPAL_PG_DSN", ""))
    parser.add_argument("--public-schema", default="public")
    parser.add_argument("--tenant-schema", default="lib_ws_default")
    parser.add_argument("--prefix", default="claim_")
    args = parser.parse_args()
    if not args.dsn:
        print(json.dumps({"ok": False, "error": "SCIPAL_PG_DSN/--dsn is required"}))
        return 2
    columns = load_columns(args.dsn, (args.public_schema, args.tenant_schema), args.prefix)
    result = compare_columns(
        columns.get(args.public_schema, {}),
        columns.get(args.tenant_schema, {}),
    )
    result["schemas"] = [args.public_schema, args.tenant_schema]
    result["prefix"] = args.prefix
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
