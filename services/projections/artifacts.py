"""Read-only artifact detail projection for the artifact UI (M6c)."""
from __future__ import annotations

from typing import Any

from services.artifacts.manifest import get_manifest, list_events, list_revisions
from services.artifacts.publication import publication_record


def artifact_detail(artifact_id: str) -> dict[str, Any] | None:
    artifact = get_manifest(artifact_id)
    if not artifact:
        return None
    try:
        publication = publication_record(artifact_id)
    except Exception as exc:  # noqa: BLE001
        publication = {"ok": False, "error": str(exc)}
    return {
        "artifact": artifact,
        "revisions": [dict(row) for row in list_revisions(artifact_id)],
        "events": [dict(row) for row in list_events(artifact_id)],
        "publication": publication,
    }
