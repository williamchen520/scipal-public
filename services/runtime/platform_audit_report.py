"""K7.3: operational audit report for the Bio platform."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.platform_readiness import platform_readiness


def _iso(value: Any) -> Any:
    return value.isoformat() if hasattr(value, "isoformat") else value


def build_audit_report(workspace_id: str, readiness: dict[str, Any], recent: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    return {
        "workspace_id": workspace_id,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "readiness": readiness,
        "recent": recent,
        "counts": {key: len(value) for key, value in recent.items()},
    }


def platform_audit_report(workspace_id: str, *, limit: int = 10) -> dict[str, Any]:
    limit = max(1, min(int(limit), 100))
    with core_connection() as pg:
        set_search_path(pg, "public")
        contracts = [dict(row) for row in pg.execute(
            "SELECT contract_id,tool_id,tool_version,status,contract_hash,approved_by,approved_at "
            "FROM bio_tool_contracts WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        validations = [dict(row) for row in pg.execute(
            "SELECT validation_id,case_id,tier,status,tool_id,tool_version,contract_id,contract_hash,created_at "
            "FROM bio_validation_records WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        incidents = [dict(row) for row in pg.execute(
            "SELECT incident_id,run_id,status,error_code,error_class,retryable,created_at "
            "FROM bio_execution_incidents WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        repairs = [dict(row) for row in pg.execute(
            "SELECT repair_id,incident_id,status,repair_type,diagnosis,created_at "
            "FROM bio_repair_records WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        runs = [dict(row) for row in pg.execute(
            "SELECT run_id,status,tool_id,tool_version,validation_tier,created_at "
            "FROM experiment_runs WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
    for rows in (contracts, validations, incidents, repairs, runs):
        for row in rows:
            for key in ("approved_at", "created_at"):
                if key in row:
                    row[key] = _iso(row[key])
    return build_audit_report(workspace_id, platform_readiness(workspace_id), {
        "tool_contracts": contracts, "validations": validations, "incidents": incidents,
        "repairs": repairs, "runs": runs,
    })
