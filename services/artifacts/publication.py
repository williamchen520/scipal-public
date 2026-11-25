"""Publication gate for formal artifact citation."""
from __future__ import annotations

import hashlib
from typing import Any

from services.artifacts.manifest import content_hash, get_manifest, list_revisions
from services.artifacts.store import get as get_payload, get_revision
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def publication_checks(
    artifact: dict[str, Any],
    sources: list[dict[str, Any]],
    *,
    payload_ok: bool,
) -> dict[str, bool]:
    claim_ids = [str(item) for item in (artifact.get("source_claim_ids") or [])]
    expected = artifact.get("source_claim_hashes") or {}
    source_ids = {str(item.get("claim_id") or "") for item in sources}
    sources_frozen = bool(sources) and all(
        str(expected.get(str(item.get("claim_id") or "")) or "")
        == content_hash(str(item.get("claim_text") or ""))
        for item in sources
    )
    return {
        "scope_formal": str(artifact.get("scope") or "") == "formal",
        "state_accepted": str(artifact.get("state") or "") == "accepted",
        "not_ephemeral": str(artifact.get("storage_mode") or "") != "ephemeral",
        "content_hash": bool(str(artifact.get("content_hash") or "").strip()),
        "payload_hash_valid": payload_ok,
        "sources_nonempty": bool(claim_ids),
        "sources_exist": bool(claim_ids) and all(claim_id in source_ids for claim_id in claim_ids),
        "sources_formal": bool(sources)
        and all(str(item.get("scope") or "") == "formal" for item in sources),
        "sources_accepted": bool(sources)
        and all(str(item.get("status") or "") == "accepted" for item in sources),
        "sources_frozen": sources_frozen,
    }


def publication_record(artifact_id: str) -> dict[str, Any]:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")

    claim_ids = [str(item) for item in (artifact.get("source_claim_ids") or [])]
    with core_connection() as pg:
        set_search_path(pg, "claims")
        sources = [
            dict(row)
            for row in pg.execute(
                "SELECT claim_id,scope,status,claim_text FROM claim_cards WHERE claim_id = ANY(%s)",
                (claim_ids,),
            ).fetchall()
        ]

    payload = None
    if str(artifact.get("storage_ref") or "").startswith("artifact://"):
        payload = get_payload(artifact_id)
    payload_ok = bool(
        payload
        and hashlib.sha256(payload["content"]).hexdigest()
        == str(artifact.get("content_hash") or "")
    )

    revisions = list_revisions(artifact_id)
    revision_payloads_valid = True
    for revision in revisions:
        stored = get_revision(artifact_id, int(revision["revision"]))
        if not stored or stored["sha256"] != revision["content_hash"]:
            revision_payloads_valid = False
            break
    latest_revision = revisions[-1] if revisions else None
    current_matches_latest = (
        True if latest_revision is None
        else str(latest_revision["content_hash"]) == str(artifact.get("content_hash") or "")
    )
    checks = publication_checks(artifact, sources, payload_ok=payload_ok)
    checks["revision_payloads_valid"] = revision_payloads_valid
    checks["current_matches_latest_revision"] = current_matches_latest
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "artifact_id": artifact_id,
        "scope": artifact.get("scope"),
        "state": artifact.get("state"),
        "content_hash": artifact.get("content_hash"),
        "storage_mode": artifact.get("storage_mode"),
        "source_claim_ids": claim_ids,
        "source_claim_scopes": {
            str(item["claim_id"]): str(item.get("scope") or "") for item in sources
        },
        "source_claim_statuses": {
            str(item["claim_id"]): str(item.get("status") or "") for item in sources
        },
        "source_claim_hashes": {
            str(item["claim_id"]): content_hash(str(item.get("claim_text") or ""))
            for item in sources
        },
        "revision_count": len(revisions),
        "latest_revision": latest_revision,
        "revision_payloads_valid": revision_payloads_valid,
        "current_matches_latest_revision": current_matches_latest,
        "citation": (
            f"SciPal artifact {artifact_id} "
            f"(sha256:{artifact.get('content_hash')}; class:{artifact.get('artifact_class')})"
            if all(checks.values()) else ""
        ),
    }
