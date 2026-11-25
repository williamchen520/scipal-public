"""Publication gate for formal artifact citation."""
from __future__ import annotations

import hashlib
import json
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


def _claim_signoff_evidence_ok(payload: Any, claim_ids: list[str]) -> tuple[bool, dict[str, Any]]:
    """Recompute evidence audit for a claim_signoff artifact."""
    if not isinstance(payload, dict):
        return False, {"reason": "payload is not a JSON object"}
    if payload.get("kind") != "claim_signoff":
        return False, {"reason": "payload kind is not claim_signoff"}
    claim_id = str(payload.get("claim_id") or "")
    if not claim_id or claim_id not in claim_ids:
        return False, {"reason": "payload claim_id is not a source claim"}
    embedded = payload.get("evidence_audit") if isinstance(payload.get("evidence_audit"), dict) else {}
    formal = payload.get("formal_gate") if isinstance(payload.get("formal_gate"), dict) else {}
    if not embedded.get("ok") or not formal.get("ok"):
        return False, {"reason": "embedded evidence audit or formal gate is not ok"}
    from services.claims import pg_read
    from services.evidence.anchors import attach_anchors

    claim = pg_read.get_claim(claim_id)
    if not claim:
        return False, {"reason": "claim not found"}
    rows = attach_anchors(list(claim.get("evidence") or []))
    support = [row for row in rows if row.get("relation") == "supports"]
    node_ids = [str(row.get("node_id") or "") for row in rows if row.get("node_id")]
    strengths = []
    for row in rows:
        try:
            strengths.append(float(row.get("strength")))
        except (TypeError, ValueError):
            strengths.append(None)
    anchors = [row.get("anchor") or {} for row in rows]
    checks = {
        "has_evidence": bool(rows),
        "has_support": bool(support),
        "all_anchored": bool(rows) and all(a.get("status") == "complete" for a in anchors),
        "strength_valid": all(s is not None and 0.0 <= s <= 1.0 for s in strengths),
        "no_duplicate_nodes": len(node_ids) == len(set(node_ids)),
    }
    return all(checks.values()), {"claim_id": claim_id, "checks": checks}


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
    signoff_ok = True
    signoff_detail: dict[str, Any] = {"applicable": False}
    payload_data = None
    if payload:
        try:
            payload_data = json.loads(payload["content"])
        except (TypeError, ValueError, json.JSONDecodeError):
            payload_data = None
    if str(artifact.get("artifact_class") or "") == "claim_signoff":
        signoff_ok, signoff_detail = _claim_signoff_evidence_ok(payload_data, claim_ids)
    checks["claim_signoff_evidence_audit"] = signoff_ok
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
        "signoff_evidence_audit": signoff_detail,
        "citation": (
            f"SciPal artifact {artifact_id} "
            f"(sha256:{artifact.get('content_hash')}; class:{artifact.get('artifact_class')})"
            if all(checks.values()) else ""
        ),
    }
