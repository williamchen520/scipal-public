"""Stage II feedback refinement for BioContextPack.

Feedback may attach evidence to episodic context and refine candidate
procedural memory. Approved authority and approved skills are never mutated.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from services.runtime.bio_context import ContextPackError, context_digest, validate_context_pack

FEEDBACK_KINDS = frozenset({
    "human_acceptance", "human_rejection", "validation_failure", "incident",
})
MAX_FEEDBACK_ROUNDS = 2
MAX_LINKS_PER_FEEDBACK = 1


def refine_context_pack(
    pack: dict[str, Any],
    feedback: list[dict[str, Any]],
    *,
    round_number: int = 1,
    max_rounds: int = MAX_FEEDBACK_ROUNDS,
) -> dict[str, Any]:
    if not isinstance(pack, dict):
        raise ContextPackError("context pack must be an object")
    errors = validate_context_pack(pack)
    if errors:
        raise ContextPackError("; ".join(errors))
    if not isinstance(feedback, list):
        raise ContextPackError("feedback must be a list")
    if round_number < 1 or max_rounds < 1 or round_number > max_rounds:
        raise ContextPackError("feedback refinement round is out of bounds")
    result = deepcopy(pack)
    nodes = {
        str(node.get("node_id") or ""): node
        for node in result.get("nodes") or []
        if isinstance(node, dict) and node.get("node_id")
    }
    edges = result.setdefault("edges", [])
    edge_keys = {_edge_key(edge) for edge in edges}
    for item in feedback:
        if not isinstance(item, dict):
            raise ContextPackError("feedback item must be an object")
        feedback_id = str(item.get("feedback_id") or "").strip()
        kind = str(item.get("kind") or "").strip()
        target_id = str(item.get("target_node_id") or "").strip()
        if not feedback_id or not kind or not target_id:
            raise ContextPackError("feedback requires feedback_id, kind and target_node_id")
        if kind not in FEEDBACK_KINDS:
            raise ContextPackError(f"unknown feedback kind: {kind}")
        if target_id not in nodes:
            raise ContextPackError(f"unknown feedback target: {target_id}")
        node_id = f"feedback:{feedback_id}"
        if node_id in nodes:
            continue
        feedback_node = {
            "node_id": node_id,
            "layer": "episodic",
            "type": "feedback_event",
            "label": feedback_id,
            "attributes": {
                "kind": kind,
                "target_node_id": target_id,
                "reason": str(item.get("reason") or ""),
                "evidence_refs": [str(ref) for ref in item.get("evidence_refs") or []],
                "round": round_number,
            },
        }
        result["nodes"].append(feedback_node)
        nodes[node_id] = feedback_node
        edits = 0
        edge = {"src": node_id, "dst": target_id, "relation": "feedback",
                "provenance": kind}
        if edits < MAX_LINKS_PER_FEEDBACK and _edge_key(edge) not in edge_keys:
            edges.append(edge)
            edge_keys.add(_edge_key(edge))
            edits += 1
        target = nodes[target_id]
        if (
            target.get("layer") == "procedural"
            and str((target.get("attributes") or {}).get("status") or "") in {"candidate", "candidate_refined"}
        ):
            attributes = target.setdefault("attributes", {})
            refs = list(attributes.get("feedback_refs") or [])
            if feedback_id not in refs:
                refs.append(feedback_id)
                attributes["feedback_refs"] = refs
                attributes["last_feedback_kind"] = kind
                attributes["last_feedback_reason"] = str(item.get("reason") or "")
                attributes["refinement_round"] = round_number
                attributes["status"] = "candidate_refined"
    result["context_digest"] = context_digest(result)
    errors = validate_context_pack(result)
    if errors:
        raise ContextPackError("; ".join(errors))
    return result


def _edge_key(edge: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(edge.get("src") or ""),
        str(edge.get("dst") or ""),
        str(edge.get("relation") or ""),
    )
