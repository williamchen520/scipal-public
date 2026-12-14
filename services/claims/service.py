"""Claim service facade (PostgreSQL only).

SQLite implementation lives in tests/support_sqlite_claims.py.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

RELATIONS = {"supports", "refutes", "mentions", "underdetermines"}
DECISIONS = {"accept", "revise", "reject", "contest"}
SCOPES = {"working", "formal"}
_PMC_VERSION_RE = re.compile(r"^(paper_PMC\d+)(?:_[0-9a-f]{8}(?:_xml)?)?$")


def canonical_paper_id(value: str) -> str:
    """Collapse versioned PMC aliases to one paper identity for independence checks."""
    value = str(value or "").strip()
    match = _PMC_VERSION_RE.match(value)
    return match.group(1) if match else value


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _event_row(claim_id: str, action: str, actor: str, note: str, now: str) -> dict:
    return {
        "event_id": f"evt_{hashlib.sha1((claim_id + action + now).encode()).hexdigest()[:12]}",
        "claim_id": claim_id,
        "action": action,
        "actor": actor,
        "note": note,
        "created_at": now,
    }


def connect(db_path=None):
    # Kept for call-site compatibility; storage is PostgreSQL-only.
    return None


def ensure_schema(db_path=None) -> None:
    return None


def list_claims(conn=None, limit: int = 50) -> List[Dict[str, Any]]:
    from services.claims import pg_read

    return pg_read.list_claims(limit)


def get_claim(conn=None, claim_id: str = "") -> Optional[Dict[str, Any]]:
    from services.claims import pg_read

    return pg_read.get_claim(claim_id)


def create_claim(conn=None, data: Optional[Dict[str, Any]] = None, actor: str = "human") -> str:
    from services.claims import pg_writes

    data = data or {}
    claim_id = data.get("claim_id") or "claim_" + hashlib.sha1(
        (data.get("claim_text") or "").encode("utf-8")
    ).hexdigest()[:12]
    now = _now()
    card = {
        "claim_id": claim_id,
        "workspace_id": data.get("workspace_id") or "ws_default",
        "title": data.get("title") or data.get("claim_text", "")[:80],
        "claim_text": data.get("claim_text") or "",
        "claim_type": data.get("claim_type") or "empirical",
        "status": data.get("status") or "draft",
        "scope": data.get("scope") or "working",
        "confidence": float(data.get("confidence") or 0.0),
        "qualifiers_json": json.dumps(data.get("qualifiers") or {}, ensure_ascii=False),
        "corpus_json": json.dumps(data.get("corpus") or [], ensure_ascii=False),
        "warrant": data.get("warrant") or "",
        "backing": data.get("backing") or "",
        "rebuttal": data.get("rebuttal") or "",
        "strongest_counter": data.get("strongest_counter") or "",
        "writing_brief": json.dumps(data.get("writing_brief") or {}, ensure_ascii=False),
        "decision": data.get("decision") or "pending",
        "created_at": data.get("created_at") or now,
        "updated_at": now,
    }
    event = _event_row(claim_id, "create", actor, "", now)
    pg_writes.create_claim(card, event)
    return claim_id


def set_scope(claim_id: str, scope: str, *, actor: str = "human", note: str = "") -> Dict[str, Any]:
    from services.claims import pg_read, pg_writes

    if scope not in SCOPES:
        raise ValueError("scope must be working/formal")
    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    if scope == "formal":
        gate = formal_gate(claim_id, require_scope=False)
        if not gate.get("ok"):
            raise ValueError(f"formal gate failed: {gate.get('checks')}")
    now = _now()
    fields = {"scope": scope, "updated_at": now}
    if scope == "formal":
        fields["formalized_at"] = now
        fields["formalized_by"] = actor
    pg_writes.update_claim(claim_id, fields, _event_row(claim_id, f"scope:{scope}", actor, note, now))
    return pg_read.get_claim(claim_id) or {}


def formal_gate(claim_id: str, *, require_scope: bool = True) -> Dict[str, Any]:
    from services.claims import pg_read

    card = pg_read.get_claim(claim_id)
    if not card:
        raise ValueError("claim not found")
    evidence = card.get("evidence") or []
    relations = {}
    for item in evidence:
        key = str(item.get("relation") or "")
        relations[key] = relations.get(key, 0) + 1
    from services.arbitration.service import ArbitrationService, positions_for_claim

    positions = positions_for_claim(card)
    decision = ArbitrationService().evaluate_claim(claim_id, positions)
    state = str(decision.state)
    conflict = bool(decision.conflict)
    arbitration_required = conflict and state == "none"
    arbitration_resolved = (not conflict) or state in {"accepted_main", "accepted_side"}
    papers = {
        canonical_paper_id(str(item.get("paper_id") or ""))
        for item in evidence
        if str(item.get("paper_id") or "").strip()
    }
    def computed_payload(item):
        value = item.get("computed_json") or {}
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                value = {}
        return value if isinstance(value, dict) else {}

    computed_sources = set()
    for item in evidence:
        if str(item.get("source_type") or "") != "computed":
            continue
        computed = computed_payload(item)
        run_id = str(computed.get("run_id") or "").strip()
        artifact_id = str(computed.get("artifact_id") or "").strip()
        if run_id and artifact_id:
            computed_sources.add(f"computed:{run_id}:{artifact_id}")
    independent_sources = papers | computed_sources
    from services.db.pg_pool import core_connection
    from services.db.tenant_pilot import set_search_path

    with core_connection() as pg:
        set_search_path(pg, "claims")
        stale_rows = pg.execute(
            "SELECT hc.hypothesis_id,hc.based_on_version,h.current_version,h.title "
            "FROM hypothesis_claims hc JOIN hypotheses h ON h.hypothesis_id=hc.hypothesis_id "
            "WHERE hc.claim_id=%s AND hc.based_on_version IS NOT NULL "
            "AND hc.based_on_version < h.current_version",
            (claim_id,),
        ).fetchall()
    stale_hypotheses = [dict(row) for row in stale_rows]

    checks = {
        "claim_text": bool(str(card.get("claim_text") or "").strip()),
        "scope_formal": (not require_scope) or str(card.get("scope") or "") == "formal",
        "has_evidence": len(evidence) > 0,
        "evidence_snapshot": bool(evidence)
        and all(
            (
                bool(str(computed_payload(item).get("run_id") or "").strip())
                and bool(str(computed_payload(item).get("artifact_id") or "").strip())
            )
            if str(item.get("source_type") or "") == "computed"
            else bool(str(item.get("corpus_snapshot_id") or "").strip())
            for item in evidence
        ),
        # legacy key: formal gate now counts computed artifacts as sources too
        "independent_papers": len(independent_sources) >= 2,
        "independent_sources": len(independent_sources) >= 2,
        "anchors": bool(evidence)
        and all(
            (
                bool(str(item.get("node_id") or "").strip())
                and bool(str(computed_payload(item).get("run_id") or "").strip())
                and bool(str(computed_payload(item).get("artifact_id") or "").strip())
            )
            if str(item.get("source_type") or "") == "computed"
            else (
                str(item.get("node_type") or "") == "sentence"
                and bool(str(item.get("node_id") or "").strip())
            )
            for item in evidence
        ),
        "arbitration_resolved": arbitration_resolved,
        "not_stale": not stale_hypotheses,
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "evidence_count": len(evidence),
        "independent_papers": len(papers),
        "independent_sources": len(independent_sources),
        "relations": relations,
        "conflict": conflict,
        "arbitration_required": arbitration_required,
        "arbitration_state": state,
        "stale_hypotheses": stale_hypotheses,
        "scope": card.get("scope"),
        "claim_id": claim_id,
    }


def add_evidence(conn=None, claim_id: str = "", sentence_id: str = "", relation: str = "supports", rationale: str = "", strength: float = 0.5, corpus_snapshot_id: str = "") -> Dict[str, Any]:
    from services.claims import pg_write

    return pg_write.add_evidence(
        claim_id, sentence_id, relation, rationale=rationale, strength=strength,
        corpus_snapshot_id=corpus_snapshot_id,
    )


def add_note(conn=None, claim_id: str = "", note: str = "") -> Dict[str, Any]:
    from services.claims import pg_write

    return pg_write.add_note(claim_id, note)


def set_writing_brief(conn=None, claim_id: str = "", brief: Optional[Dict[str, Any]] = None, actor: str = "human") -> Dict[str, Any]:
    from services.claims import pg_read, pg_writes

    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    now = _now()
    pg_writes.update_claim(
        claim_id,
        {"writing_brief": json.dumps(brief or {}, ensure_ascii=False), "updated_at": now},
        _event_row(claim_id, "writing_brief", actor, "", now),
    )
    return pg_read.get_claim(claim_id) or {}


def search_candidates(conn=None, claim_id: str = "", direction: str = "support", limit: int = 5) -> List[Dict[str, Any]]:
    from services.claims import pg_search

    return pg_search.search_candidates(claim_id, direction=direction, limit=limit)


def interrogate(conn=None, claim_id: str = "", direction: str = "support", use_llm: bool = False, llm_client=None, retriever=None, limit: int = 5) -> List[Dict[str, Any]]:
    from services.claims import pg_search

    return pg_search.interrogate(
        claim_id, direction=direction, use_llm=use_llm, llm_client=llm_client, retriever=retriever, limit=limit
    )


def decide(conn=None, claim_id: str = "", decision: str = "", note: str = "", actor: str = "human") -> Dict[str, Any]:
    from services.claims import pg_write

    return pg_write.decide(claim_id, decision, note=note, actor=actor)
