"""Claim formal gate; separated to avoid claims service/write cycles."""
from __future__ import annotations

import json
from typing import Any, Dict

from services.claims.common import canonical_paper_id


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
