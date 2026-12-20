"""K7.3: operational audit report for the Bio platform."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.audit.chain import verify_workspace
from services.governance.approvals import (
    ApprovalRecord,
    approval_effective_state,
    approval_signature_status,
)
from services.runtime.platform_readiness import platform_readiness


def _iso(value: Any) -> Any:
    return value.isoformat() if hasattr(value, "isoformat") else value


def build_audit_report(
    workspace_id: str,
    readiness: dict[str, Any],
    recent: dict[str, list[dict[str, Any]]],
    *,
    audit_chain: dict[str, Any] | None = None,
    gate_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    report = {
        "workspace_id": workspace_id,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "readiness": readiness,
        "recent": recent,
        "counts": {key: len(value) for key, value in recent.items()},
    }
    if audit_chain is not None:
        report["audit_chain"] = audit_chain
    if gate_counts is not None:
        report["gate_counts"] = gate_counts
    return report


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
            "WITH recent_runs AS MATERIALIZED ("
            "SELECT run_id,status,tool_id,tool_version,validation_tier,"
            "planned_json,created_at FROM experiment_runs "
            "WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s"
            ") SELECT run_id,status,tool_id,tool_version,validation_tier,"
            "planned_json::jsonb->'parameter_stale_check'->>'status' AS parameter_stale_status,"
            "planned_json::jsonb->'parameter_memory' AS parameter_memory,created_at "
            "FROM recent_runs ORDER BY created_at DESC",
            (workspace_id, limit),
        ).fetchall()]
        approvals = [dict(row) for row in pg.execute(
            "SELECT approval_id,workspace_id,actor_id,action,target_type,target_id,target_digest,"
            "scope,expires_at,nonce,single_use,used_at,state,revocation_reason,signature,created_at "
            "FROM human_approvals WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        derivations = [dict(row) for row in pg.execute(
            "SELECT derivation_id,code_workspace_id,status,test_status,"
            "parameter_digest,critical_parameter_digest,runtime_parameter_digest,created_at "
            "FROM code_derivations WHERE workspace_id=%s ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        tool_releases = [dict(row) for row in pg.execute(
            "SELECT tool_id,version,release_status,derivation_id,"
            "parameter_digest,critical_parameter_digest,runtime_parameter_digest,updated_at "
            "FROM experiment_tools WHERE workspace_id=%s AND release_status<>'legacy' "
            "ORDER BY updated_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        audit_events = [dict(row) for row in pg.execute(
            "SELECT event_id,aggregate_type,aggregate_id,action,result,actor_id,actor_type,"
            "auth_method,object_digest,parameter_digest,gate_id,rule_id,gate_status,approval_id,"
            "checkpoint_id,run_id,created_at "
            "FROM audit_events WHERE workspace_id=%s ORDER BY created_at DESC,event_id DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        memories = [dict(row) for row in pg.execute(
            "SELECT memory_id,tool_id,tool_version,parameter_name,"
            "value_json AS value,dataset_id,outcome,status,reason,expires_at,created_at "
            "FROM parameter_memories WHERE workspace_id=%s "
            "ORDER BY created_at DESC LIMIT %s",
            (workspace_id, limit),
        ).fetchall()]
        gate_rows = pg.execute(
            "SELECT gate_status,count(*) AS count FROM audit_events "
            "WHERE workspace_id=%s AND gate_status<>'' GROUP BY gate_status",
            (workspace_id,),
        ).fetchall()
        gate_counts = {str(row["gate_status"]): int(row["count"]) for row in gate_rows}
        audit_chain = verify_workspace(pg, workspace_id)
    for rows in (
        contracts, validations, incidents, repairs, runs, approvals,
        derivations, tool_releases, audit_events, memories,
    ):
        for row in rows:
            for key in ("approved_at", "created_at", "expires_at", "used_at", "updated_at"):
                if key in row:
                    row[key] = _iso(row[key])
            if "event_id" in row:
                row["event_id"] = str(row["event_id"])
    for row in approvals:
        try:
            record = ApprovalRecord.from_row(row)
            row["signature_status"] = approval_signature_status(record)
            row["effective_state"] = approval_effective_state(record)
        except Exception:  # noqa: BLE001 - malformed rows should not hide the report
            row["signature_status"] = "invalid"
            row["effective_state"] = "invalid"
    return build_audit_report(workspace_id, platform_readiness(workspace_id), {
        "tool_contracts": contracts, "validations": validations, "incidents": incidents,
        "repairs": repairs, "runs": runs, "approvals": approvals,
        "code_derivations": derivations, "tool_releases": tool_releases,
        "audit_events": audit_events, "parameter_memories": memories,
    }, audit_chain=audit_chain, gate_counts=gate_counts)
