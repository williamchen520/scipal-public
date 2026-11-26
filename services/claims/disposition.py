"""Per-claim evidence-gap disposition: A add evidence, B weaken, C retire."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from services.claims import pg_read
from services.claims.pg_writes import update_claim

CHOICES = {
    "A": "add_evidence",
    "B": "weaken",
    "C": "retire",
}


def normalize_choice(value: str) -> str:
    choice = str(value or "").strip().upper()
    if choice not in CHOICES:
        raise ValueError("choice must be A, B, or C")
    return choice


def set_disposition(claim_id: str, choice: str, note: str = "", actor: str = "human") -> dict:
    choice = normalize_choice(choice)
    claim = pg_read.get_claim(claim_id)
    if not claim:
        raise ValueError("claim not found")
    now = datetime.now(timezone.utc).isoformat()
    detail = {"choice": choice, "label": CHOICES[choice], "note": (note or "").strip(), "actor": actor}
    update_claim(
        claim_id,
        {"updated_at": now},
        {
            "event_id": "evt_" + hashlib.sha1(f"{claim_id}:disposition:{now}".encode()).hexdigest()[:16],
            "claim_id": claim_id,
            "action": "disposition",
            "actor": actor,
            "note": json.dumps(detail, ensure_ascii=False),
            "created_at": now,
        },
    )
    return {"claim_id": claim_id, **detail, "created_at": now}


def get_disposition(claim_id: str) -> dict:
    claim = pg_read.get_claim(claim_id)
    if not claim:
        raise ValueError("claim not found")
    for event in claim.get("events") or []:
        if event.get("action") != "disposition":
            continue
        try:
            detail = json.loads(str(event.get("note") or "{}"))
        except ValueError:
            continue
        if isinstance(detail, dict):
            detail.setdefault("claim_id", claim_id)
            detail.setdefault("created_at", event.get("created_at"))
            return detail
    return {"claim_id": claim_id, "choice": None, "label": None, "note": None, "created_at": None}
