"""Deterministic stage policies and token budgets for BioContextPack."""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import (
    ContextPackError,
    STAGES,
    context_digest,
    validate_context_pack,
)
from services.runtime.canonical_json import dumps

DENIED_ATTRIBUTE_KEYS = frozenset({
    "raw", "rows", "records", "samples", "payload", "content", "patients",
})

STAGE_POLICIES: dict[str, dict[str, Any]] = {
    "plan": {
        "budget": 3000,
        "required": ("case_context",),
        "priority": (
            "case_context", "tool_release", "evidence_ref", "task_graph",
            "candidate_skill", "inspection_episode", "run", "audit_event",
        ),
    },
    "qc": {
        "budget": 1500,
        "required": ("case_context",),
        "priority": (
            "case_context", "inspection_episode", "run", "evidence_ref",
            "candidate_skill", "task_graph", "tool_release", "audit_event",
        ),
    },
    "run": {
        "budget": 2500,
        "required": ("case_context", "task_graph"),
        "priority": (
            "case_context", "task_graph", "tool_release", "run",
            "inspection_episode", "candidate_skill", "evidence_ref", "audit_event",
        ),
    },
    "interpret": {
        "budget": 4000,
        "required": ("case_context", "run"),
        "priority": (
            "case_context", "run", "evidence_ref", "task_graph",
            "tool_release", "audit_event", "candidate_skill", "inspection_episode",
        ),
    },
    "review": {
        "budget": 2500,
        "required": ("case_context", "audit_event"),
        "priority": (
            "case_context", "audit_event", "evidence_ref", "tool_release",
            "candidate_skill", "task_graph", "run", "inspection_episode",
        ),
    },
    "code": {
        "budget": 2000,
        "required": ("case_context",),
        "priority": (
            "case_context", "task_graph", "tool_release", "evidence_ref",
            "candidate_skill", "inspection_episode", "run", "audit_event",
        ),
    },
}


def _redact_node(node: dict[str, Any]) -> dict[str, Any]:
    attributes = dict(node.get("attributes") or {})
    for key in list(attributes):
        if str(key).lower() in DENIED_ATTRIBUTE_KEYS:
            attributes.pop(key, None)
    cleaned = {key: value for key, value in node.items() if str(key).lower() not in DENIED_ATTRIBUTE_KEYS}
    cleaned["attributes"] = attributes
    return cleaned


def _estimate_tokens(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> int:
    return max(1, len(dumps({"nodes": nodes, "edges": edges})) // 4)


def _selected_edges(pack: dict[str, Any], selected_ids: set[str]) -> list[dict[str, Any]]:
    return [
        edge for edge in pack.get("edges") or []
        if str(edge.get("src") or "") in selected_ids
        and str(edge.get("dst") or "") in selected_ids
    ]


def apply_stage_policy(
    pack: dict[str, Any], *, stage: str | None = None, token_budget: int | None = None,
) -> dict[str, Any]:
    """Select a deterministic, budgeted slice of a pack for one stage."""
    if not isinstance(pack, dict):
        raise ContextPackError("context pack must be an object")
    target_stage = str(stage or pack.get("stage") or "")
    if target_stage not in STAGES or target_stage not in STAGE_POLICIES:
        raise ContextPackError(f"unknown stage: {target_stage}")
    policy = STAGE_POLICIES[target_stage]
    requested = token_budget if token_budget is not None else int(pack.get("token_budget") or 0)
    budget = max(1, min(requested or policy["budget"], policy["budget"]))
    priority = {name: index for index, name in enumerate(policy["priority"])}
    allowed = set(priority)
    nodes = []
    for raw in pack.get("nodes") or []:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("type") or "") not in allowed:
            continue
        nodes.append(_redact_node(raw))
    nodes.sort(key=lambda item: (
        priority[str(item.get("type") or "")],
        str(item.get("node_id") or ""),
    ))
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    for node in nodes:
        node_id = str(node.get("node_id") or "")
        if not node_id:
            continue
        edges = _selected_edges(pack, selected_ids | {node_id})
        if _estimate_tokens(selected + [node], edges) > budget:
            continue
        selected.append(node)
        selected_ids.add(node_id)
    missing = [
        required for required in policy["required"]
        if required not in {str(node.get("type") or "") for node in selected}
    ]
    if missing:
        raise ContextPackError(
            "stage context missing required types: " + ", ".join(missing)
        )
    edges = _selected_edges(pack, selected_ids)
    selected_refs = {
        str((node.get("attributes") or {}).get("ref") or "")
        for node in selected
        if node.get("type") == "evidence_ref"
    }
    result = {
        **pack,
        "stage": target_stage,
        "token_budget": budget,
        "tokens_used": _estimate_tokens(selected, edges),
        "nodes": selected,
        "edges": edges,
        "evidence_refs": [
            str(ref) for ref in pack.get("evidence_refs") or []
            if str(ref) in selected_refs
        ],
    }
    result["context_digest"] = context_digest(result)
    errors = validate_context_pack(result)
    if errors:
        raise ContextPackError("; ".join(errors))
    return result
