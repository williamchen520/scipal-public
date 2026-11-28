"""Human approval record for irreversible external artifact release."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from services.artifacts.manifest import append_event, get_manifest, list_events
from services.artifacts.publication import publication_record

TARGETS = {"external", "pdf", "kb", "docx"}


def approve_release(artifact_id: str, *, target: str, note: str, actor: str = "human") -> dict:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")
    if target not in TARGETS:
        raise ValueError("target must be external/pdf/kb/docx")
    note = (note or "").strip()
    if not note:
        raise ValueError("release note is required")
    publication = publication_record(artifact_id)
    if not publication.get("ok"):
        raise ValueError("publication gate is not PASS")
    now = datetime.now(timezone.utc).isoformat()
    release_id = "rel_" + hashlib.sha1(
        f"{artifact_id}:{publication.get('content_hash')}:{now}:{note}".encode()
    ).hexdigest()[:16]
    detail = {
        "release_id": release_id,
        "artifact_id": artifact_id,
        "content_hash": publication.get("content_hash"),
        "citation": publication.get("citation"),
        "target": target,
        "note": note,
        "approved_by": actor,
        "approved_at": now,
    }
    append_event(artifact_id, "release_approved", actor, json.dumps(detail, ensure_ascii=False))
    return detail


def release_status(artifact_id: str) -> dict:
    if not get_manifest(artifact_id):
        raise ValueError("artifact not found")
    for event in list_events(artifact_id):
        if event.get("action") != "release_approved":
            continue
        try:
            detail = json.loads(str(event.get("note") or "{}"))
        except ValueError:
            detail = {}
        if isinstance(detail, dict):
            detail.setdefault("approved_at", event.get("created_at"))
            return {"released": True, "release": detail}
    return {"released": False, "release": None}
