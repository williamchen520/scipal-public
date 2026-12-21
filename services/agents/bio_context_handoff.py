"""Provider boundary for BioContextPack handoff."""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import validate_context_pack

DENIED_KEYS = frozenset({
    "raw", "rows", "records", "samples", "payload", "content", "patients",
})


def context_payload(pack: dict[str, Any]) -> dict[str, Any]:
    errors = validate_context_pack(pack)
    if errors:
        from services.runtime.bio_context import ContextPackError
        raise ContextPackError("; ".join(errors))
    nodes = []
    for raw in pack.get("nodes") or []:
        node = dict(raw)
        attributes = dict(node.get("attributes") or {})
        for key in list(attributes):
            if str(key).lower() in DENIED_KEYS:
                attributes.pop(key, None)
        node["attributes"] = attributes
        nodes.append(node)
    return {
        "context_id": str(pack.get("context_id") or ""),
        "context_digest": str(pack.get("context_digest") or ""),
        "workspace_id": str(pack.get("workspace_id") or ""),
        "case_id": str(pack.get("case_id") or ""),
        "task_id": str(pack.get("task_id") or ""),
        "run_id": str(pack.get("run_id") or ""),
        "stage": str(pack.get("stage") or ""),
        "policy_version": str(pack.get("policy_version") or ""),
        "data_class": str(pack.get("data_class") or ""),
        "token_budget": int(pack.get("token_budget") or 0),
        "tokens_used": int(pack.get("tokens_used") or 0),
        "nodes": nodes,
        "edges": list(pack.get("edges") or []),
        "evidence_refs": list(pack.get("evidence_refs") or []),
    }


def provider_handoff(
    pack: dict[str, Any], *, provider: str, allowed_tools: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Return the same bounded context view for every provider.

    Authority access is always false. Tools must go through the SciPal gateway;
    a provider cannot use this envelope to read the authority database.
    """
    return {
        "provider": str(provider or "unknown"),
        "authority_access": False,
        "tool_gateway_required": True,
        "allowed_tools": [str(item) for item in allowed_tools],
        "context": context_payload(pack),
    }
