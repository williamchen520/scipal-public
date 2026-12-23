"""PostgreSQL write adapter for claim evidence, decisions and notes."""

from __future__ import annotations

import hashlib
from typing import Any, Dict

from services.claims import pg_read, pg_writes
from services.claims.service import DECISIONS, RELATIONS, _event_row, _now
from services.db.pg_pool import pg_connection


def _sentence(sentence_id: str):
    from services.db.pg_pool import corpus_connection

    # Sentences live in the corpus database; older single-DB deployments may
    # keep them in the core database. Try corpus first, then core.
    for connection in (corpus_connection, pg_connection):
        pg = None
        try:
            pg = connection()
            row = pg.execute(
                "SELECT sentence_id, para_id, paper_id, text FROM sentences WHERE sentence_id = %s",
                (sentence_id,),
            ).fetchone()
            if row:
                return dict(row)
        except Exception:  # noqa: BLE001 - table/DSN may not exist in this deployment
            continue
        finally:
            if pg is not None:
                pg.close()
    return None


def add_evidence(
    claim_id: str,
    sentence_id: str,
    relation: str,
    *,
    rationale: str = "",
    strength: float = 0.5,
    actor: str = "human",
    corpus_snapshot_id: str = "",
) -> Dict[str, Any]:
    if relation not in RELATIONS:
        raise ValueError("invalid relation")
    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    sentence = _sentence(sentence_id)
    if not sentence:
        raise ValueError("sentence not found")
    now = _now()
    evidence_id = "cev_" + hashlib.sha1(
        f"{claim_id}:{sentence_id}:{relation}".encode()
    ).hexdigest()[:14]
    evidence = {
        "evidence_id": evidence_id,
        "claim_id": claim_id,
        "paper_id": sentence["paper_id"],
        "node_type": "sentence",
        "node_id": sentence_id,
        "relation": relation,
        "strength": float(strength),
        "quote": sentence["text"],
        "rationale": rationale,
        "source_type": "literature",
        "corpus_snapshot_id": str(corpus_snapshot_id or "").strip() or None,
        "created_at": now,
    }
    event = {
        "event_id": "evt_" + hashlib.sha1(
            (claim_id + f"evidence:{relation}" + now).encode()
        ).hexdigest()[:12],
        "claim_id": claim_id,
        "action": f"evidence:{relation}",
        "actor": actor,
        "note": sentence_id,
        "created_at": now,
    }
    pg_writes.add_evidence(evidence, event)
    return pg_read.get_claim(claim_id) or {}


def add_computed_evidence(
    claim_id: str,
    computed: dict[str, Any],
    relation: str = "supports",
    *,
    rationale: str = "",
    strength: float = 0.5,
    actor: str = "human",
    corpus_snapshot_id: str = "",
) -> Dict[str, Any]:
    """Attach a computed result (run/artifact/metric) to a claim."""
    if relation not in RELATIONS:
        raise ValueError("invalid relation")
    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    artifact_id = str(computed.get("artifact_id") or "").strip()
    metric = str(computed.get("metric") or "").strip()
    if not artifact_id or not metric:
        raise ValueError("computed evidence requires artifact_id and metric")
    now = _now()
    evidence_id = "cev_" + hashlib.sha1(
        f"{claim_id}:computed:{artifact_id}:{metric}:{relation}".encode()
    ).hexdigest()[:14]
    value = computed.get("value")
    evidence = {
        "evidence_id": evidence_id,
        "claim_id": claim_id,
        "paper_id": None,
        "node_type": "metric",
        "node_id": metric,
        "relation": relation,
        "strength": float(strength),
        "quote": f"{metric}={value}",
        "rationale": rationale,
        "source_type": "computed",
        "corpus_snapshot_id": str(corpus_snapshot_id or "").strip() or None,
        "computed_json": computed,
        "created_at": now,
    }
    event = {
        "event_id": "evt_" + hashlib.sha1(
            (claim_id + f"computed:{relation}" + now).encode()
        ).hexdigest()[:12],
        "claim_id": claim_id,
        "action": f"evidence:computed:{relation}",
        "actor": actor,
        "note": f"{artifact_id}:{metric}",
        "created_at": now,
    }
    pg_writes.add_evidence(evidence, event)
    return pg_read.get_claim(claim_id) or {}


def decide(
    claim_id: str,
    decision: str,
    *,
    note: str = "",
    actor: str = "human",
) -> Dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError("invalid decision")
    card = pg_read.get_claim(claim_id)
    if not card:
        raise ValueError("claim not found")
    if decision == "accept":
        from services.claims.service import formal_gate

        gate = formal_gate(claim_id)
        if gate.get("arbitration_required"):
            from services.arbitration.service import ArbitrationService, positions_for_claim

            ArbitrationService().ensure_claim_case(
                claim_id,
                positions_for_claim(card),
                actor=actor,
                reason="auto: support and oppose evidence present",
            )
            pg_writes.audit_denied(
                claim_id, action="decide:accept", actor=actor,
                reason="formal gate: conflicting evidence", code="ARBITRATION_REQUIRED",
            )
            raise ValueError("formal gate: conflicting evidence; H5 ticket opened")
        if not gate["ok"]:
            pg_writes.audit_denied(
                claim_id, action="decide:accept", actor=actor,
                reason=f"formal gate failed: {gate['checks']}", code="FORMAL_GATE_FAILED",
            )
            raise ValueError(f"formal gate failed: {gate['checks']}")
    status = {
        "accept": "accepted",
        "revise": "revised",
        "reject": "rejected",
        "contest": "contested",
    }[decision]
    now = _now()
    fields = {
        "status": status,
        "decision": decision,
        "decision_note": note,
        "decided_by": actor,
        "decided_at": now,
        "updated_at": now,
    }
    pg_writes.update_claim(claim_id, fields, _event_row(claim_id, f"decision:{decision}", actor, note, now))
    return pg_read.get_claim(claim_id) or {}


def add_note(claim_id: str, note: str, *, actor: str = "human") -> Dict[str, Any]:
    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    now = _now()
    pg_writes.update_claim(
        claim_id,
        {"updated_at": now},
        _event_row(claim_id, "review_note", actor, note, now),
    )
    return pg_read.get_claim(claim_id) or {}
