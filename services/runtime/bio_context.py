"""BioAgent context-pack contract: bounded, versioned, evidence-bearing context."""
from __future__ import annotations

from typing import Any

from services.runtime.canonical_json import sha256_hex

STAGES = frozenset({"plan", "qc", "run", "interpret", "review", "code"})
LAYERS = frozenset({"semantic", "episodic", "procedural"})
EDGE_RELATIONS = frozenset({"ground", "distill", "step_link", "feedback", "stale"})


class ContextPackError(ValueError):
    """Invalid BioContextPack."""


def context_digest(pack: dict[str, Any]) -> str:
    body = {key: value for key, value in pack.items() if key != "context_digest"}
    return "sha256:" + sha256_hex(body)


def validate_context_pack(pack: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(pack, dict):
        return ["context pack must be an object"]
    for field in ("context_id", "workspace_id", "case_id", "policy_version", "data_class"):
        if not str(pack.get(field) or "").strip():
            errors.append(f"{field} is required")
    stage = str(pack.get("stage") or "")
    if stage not in STAGES:
        errors.append(f"unknown stage: {stage}")
    budget = pack.get("token_budget")
    used = pack.get("tokens_used", 0)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
        errors.append("token_budget must be a positive integer")
    elif not isinstance(used, int) or isinstance(used, bool) or used < 0 or used > budget:
        errors.append("tokens_used must be between 0 and token_budget")
    for field in ("nodes", "edges", "evidence_refs"):
        if not isinstance(pack.get(field), list):
            errors.append(f"{field} must be a list")
    for field in ("versions", "freshness"):
        if not isinstance(pack.get(field), dict):
            errors.append(f"{field} must be an object")
    for node in pack.get("nodes") or []:
        if not isinstance(node, dict):
            errors.append("node must be an object")
            continue
        if not str(node.get("node_id") or "").strip():
            errors.append("node_id is required")
        if node.get("layer") not in LAYERS:
            errors.append(f"unknown node layer: {node.get('layer')}")
        if not str(node.get("type") or "").strip():
            errors.append("node type is required")
    for edge in pack.get("edges") or []:
        if not isinstance(edge, dict):
            errors.append("edge must be an object")
            continue
        if not str(edge.get("src") or "").strip() or not str(edge.get("dst") or "").strip():
            errors.append("edge src and dst are required")
        if edge.get("relation") not in EDGE_RELATIONS:
            errors.append(f"unknown edge relation: {edge.get('relation')}")
    digest = str(pack.get("context_digest") or "")
    if not digest:
        errors.append("context_digest is required")
    elif digest != context_digest(pack):
        errors.append("context_digest does not match pack")
    return errors


def build_context_pack(
    *,
    workspace_id: str,
    case_id: str,
    stage: str,
    policy_version: str,
    data_class: str,
    token_budget: int,
    nodes: list[dict[str, Any]] | None = None,
    edges: list[dict[str, Any]] | None = None,
    evidence_refs: list[str] | None = None,
    versions: dict[str, Any] | None = None,
    freshness: dict[str, Any] | None = None,
    context_id: str = "",
    task_id: str = "",
    run_id: str = "",
    consumer: str = "unknown",
    tokens_used: int = 0,
) -> dict[str, Any]:
    pack: dict[str, Any] = {
        "context_id": str(context_id or "").strip() or "ctx_pending",
        "workspace_id": workspace_id,
        "case_id": case_id,
        "task_id": task_id,
        "run_id": run_id,
        "stage": stage,
        "policy_version": policy_version,
        "data_class": data_class,
        "consumer": consumer,
        "token_budget": token_budget,
        "tokens_used": tokens_used,
        "nodes": list(nodes or []),
        "edges": list(edges or []),
        "evidence_refs": list(evidence_refs or []),
        "versions": dict(versions or {}),
        "freshness": dict(freshness or {}),
    }
    if pack["context_id"] == "ctx_pending":
        pack["context_id"] = "ctx_" + sha256_hex(
            {key: value for key, value in pack.items() if key != "context_id"}
        )[:16]
    pack["context_digest"] = context_digest(pack)
    errors = validate_context_pack(pack)
    if errors:
        raise ContextPackError("; ".join(errors))
    return pack
