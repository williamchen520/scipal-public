"""Publication gate for formal artifact citation."""
from __future__ import annotations

from typing import Any

from services.artifacts.manifest import get_manifest
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def publication_checks(artifact: dict[str, Any], source_scopes: list[str]) -> dict[str, bool]:
    return {
        "scope_formal": str(artifact.get("scope") or "") == "formal",
        "state_accepted": str(artifact.get("state") or "") == "accepted",
        "not_ephemeral": str(artifact.get("storage_mode") or "") != "ephemeral",
        "content_hash": bool(str(artifact.get("content_hash") or "").strip()),
        "sources_formal": all(scope == "formal" for scope in source_scopes),
    }


def publication_record(artifact_id: str) -> dict[str, Any]:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")
    claim_ids = [str(item) for item in (artifact.get("source_claim_ids") or [])]
    with core_connection() as pg:
        set_search_path(pg, "claims")
        rows = pg.execute(
            "SELECT claim_id,scope,status FROM claim_cards WHERE claim_id = ANY(%s)",
            (claim_ids,),
        ).fetchall()
    scopes = {str(row["claim_id"]): str(row["scope"]) for row in rows}
    missing = [claim_id for claim_id in claim_ids if claim_id not in scopes]
    checks = publication_checks(artifact, [scopes.get(claim_id, "missing") for claim_id in claim_ids])
    if missing:
        checks["sources_exist"] = False
    else:
        checks["sources_exist"] = True
    ok = all(checks.values())
    return {
        "ok": ok,
        "checks": checks,
        "artifact_id": artifact_id,
        "scope": artifact.get("scope"),
        "state": artifact.get("state"),
        "content_hash": artifact.get("content_hash"),
        "storage_mode": artifact.get("storage_mode"),
        "source_claim_ids": claim_ids,
        "source_claim_scopes": scopes,
        "citation": (
            f"SciPal artifact {artifact_id} "
            f"(sha256:{artifact.get('content_hash')}; class:{artifact.get('artifact_class')})"
            if ok else ""
        ),
    }
