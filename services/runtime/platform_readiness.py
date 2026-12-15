"""K7: platform readiness and audit summary."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Mapping

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def _count(pg, sql: str, params: tuple[Any, ...]) -> int:
    row = pg.execute(sql, params).fetchone()
    return int(list(dict(row).values())[0]) if row else 0


def build_readiness(workspace_id: str, counts: dict[str, int], providers: list[dict[str, Any]],
                    env: Mapping[str, str] | None = None) -> dict[str, Any]:
    env = os.environ if env is None else env
    provider_ids = {str(item.get("rag_id") or ""): str(item.get("status") or "") for item in providers}
    checks = [
        {"id": "approved_tool_contract", "ok": counts.get("contract_approved", 0) > 0,
         "detail": counts.get("contract_approved", 0)},
        {"id": "approved_tool_release", "ok": counts.get("release_approved", 0) > 0,
         "detail": counts.get("release_approved", 0)},
        {"id": "approved_l2_validation", "ok": counts.get("validation_l2_approved", 0) > 0,
         "detail": counts.get("validation_l2_approved", 0)},
        {"id": "tool_docs_provider", "ok": provider_ids.get("tool_docs") == "active",
         "detail": provider_ids.get("tool_docs") or "missing"},
        {"id": "literature_provider", "ok": provider_ids.get("literature") == "active" and bool(env.get("SCIPAL_INTERNAL_TOKEN")),
         "detail": {"provider": provider_ids.get("literature") or "missing", "token": bool(env.get("SCIPAL_INTERNAL_TOKEN"))}},
        {"id": "no_open_incidents", "ok": counts.get("incidents_open", 0) == 0,
         "detail": counts.get("incidents_open", 0)},
    ]
    known_limits = [
        {"id": "b4_instrument", "status": "deferred_external", "reason": "pre_research / no instrument access"},
        {"id": "real_hpc_cluster", "status": "deferred_external", "reason": "server/cluster access unavailable"},
        {"id": "real_cadd_binary", "status": "deferred_external", "reason": "CADD binary/data unavailable"},
        {"id": "wes_gwas_pilot", "status": "deferred_external", "reason": "WES/GWAS tools and data unavailable"},
    ]
    external_requirements = [
        {"id": "multi_tool_validation", "status": "deferred_external",
         "detail": {"tool_families": counts.get("validation_l2_tool_count", 0), "required": 3}},
        {"id": "real_hpc_validation", "status": "deferred_external", "reason": "external cluster/server dependency"},
        {"id": "cadd_wes_gwas_pilots", "status": "deferred_external", "reason": "external tools/data dependency"},
    ]
    blockers = [item["id"] for item in checks if not item["ok"]]
    return {
        "workspace_id": workspace_id,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "ready" if not blockers else "not_ready",
        "checks": checks,
        "blockers": blockers,
        "known_limits": known_limits,
        "external_requirements": external_requirements,
        "counts": counts,
        "rag_providers": providers,
    }


def platform_readiness(workspace_id: str) -> dict[str, Any]:
    with core_connection() as pg:
        set_search_path(pg, "public")
        counts = {
            "contract_approved": _count(pg, "SELECT count(*) FROM bio_tool_contracts WHERE workspace_id=%s AND status='approved'", (workspace_id,)),
            "release_approved": _count(pg, "SELECT count(*) FROM experiment_tools WHERE workspace_id=%s AND release_status='approved'", (workspace_id,)),
            "validation_l2_approved": _count(pg, "SELECT count(*) FROM bio_validation_records WHERE workspace_id=%s AND tier='L2' AND status='approved'", (workspace_id,)),
            "validation_l2_tool_count": _count(pg, "SELECT count(DISTINCT tool_id) FROM bio_validation_records WHERE workspace_id=%s AND tier='L2' AND status='approved'", (workspace_id,)),
            "incidents_open": _count(pg, "SELECT count(*) FROM bio_execution_incidents WHERE workspace_id=%s AND status NOT IN ('closed') AND simulation=false", (workspace_id,)),
        }
        providers = [dict(row) for row in pg.execute(
            "SELECT rag_id,status,capabilities FROM rag_providers ORDER BY rag_id"
        ).fetchall()]
    return build_readiness(workspace_id, counts, providers)
