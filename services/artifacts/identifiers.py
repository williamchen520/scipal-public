"""Read DOI identifiers from artifact audit events."""
from __future__ import annotations

import json
from typing import Any

from services.artifacts.manifest import list_events


def artifact_doi(artifact_id: str) -> dict[str, Any]:
    reserved: dict[str, Any] = {}
    for event in list_events(artifact_id):
        action = event.get("action")
        if action not in {"doi_published", "doi_reserved"}:
            continue
        try:
            detail = json.loads(str(event.get("note") or "{}"))
        except ValueError:
            continue
        if not isinstance(detail, dict) or not detail.get("doi"):
            continue
        item = {
            "doi": detail.get("doi"),
            "doi_url": f"https://doi.org/{detail['doi']}",
            "status": detail.get("status") or action,
            "deposit_id": detail.get("deposit_id"),
        }
        if action == "doi_published":
            return item
        reserved = reserved or item
    return reserved
