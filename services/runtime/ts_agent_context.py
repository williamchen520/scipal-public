"""Immutable Context Anchor for Pi / TS Agent contexts.

The anchor survives provider compaction. It is derived from a validated
BioContextPack and never replaces the pack as authority.
"""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import ContextPackError, STAGES, validate_context_pack
from services.runtime.canonical_json import sha256_hex

ANCHOR_FIELDS = (
    "context_id",
    "context_digest",
    "workspace_id",
    "case_id",
    "stage",
    "policy_version",
    "data_class",
    "evidence_refs",
    "allowed_tools",
    "forbidden_actions",
)
DEFAULT_FORBIDDEN_ACTIONS = (
    "approve",
    "promote",
    "claim.mutate",
    "tool_contract.release",
)
DENIED_KEYS = frozenset({
    "raw", "rows", "records", "samples", "payload", "content", "patients",
})


def anchor_digest(anchor: dict[str, Any]) -> str:
    body = {key: value for key, value in anchor.items() if key != "anchor_digest"}
    return "sha256:" + sha256_hex(body)


def build_context_anchor(
    pack: dict[str, Any],
    *,
    task_id: str = "",
    run_id: str = "",
    critical_parameters: list[str] | tuple[str, ...] = (),
    approval_state: dict[str, Any] | None = None,
    allowed_tools: list[str] | tuple[str, ...] = (),
    forbidden_actions: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    errors = validate_context_pack(pack)
    if errors:
        raise ContextPackError("; ".join(errors))
    versions = pack.get("versions") or {}
    anchor: dict[str, Any] = {
        "context_id": str(pack.get("context_id") or ""),
        "context_digest": str(pack.get("context_digest") or ""),
        "workspace_id": str(pack.get("workspace_id") or ""),
        "case_id": str(pack.get("case_id") or ""),
        "task_id": str(task_id or pack.get("task_id") or ""),
        "run_id": str(run_id or pack.get("run_id") or ""),
        "stage": str(pack.get("stage") or ""),
        "policy_version": str(pack.get("policy_version") or ""),
        "data_class": str(pack.get("data_class") or ""),
        "tool_release": str(versions.get("tool") or versions.get("tool_release") or ""),
        "critical_parameters": [
            str(item) for item in (
                critical_parameters or versions.get("critical_parameters") or []
            )
        ],
        "approval_state": dict(approval_state or {}),
        "evidence_refs": [str(item) for item in pack.get("evidence_refs") or []],
        "allowed_tools": [str(item) for item in allowed_tools],
        "forbidden_actions": [
            str(item) for item in (forbidden_actions or DEFAULT_FORBIDDEN_ACTIONS)
        ],
    }
    anchor["anchor_digest"] = anchor_digest(anchor)
    errors = validate_context_anchor(anchor)
    if errors:
        raise ContextPackError("; ".join(errors))
    return anchor


def validate_context_anchor(anchor: dict[str, Any]) -> list[str]:
    if not isinstance(anchor, dict):
        return ["context anchor must be an object"]
    errors: list[str] = []
    for field in ANCHOR_FIELDS:
        if not str(anchor.get(field) or "").strip() and field not in {
            "evidence_refs", "allowed_tools", "forbidden_actions",
        }:
            errors.append(f"{field} is required")
    if str(anchor.get("stage") or "") not in STAGES:
        errors.append(f"unknown anchor stage: {anchor.get('stage')}")
    for field in ("evidence_refs", "allowed_tools", "forbidden_actions", "critical_parameters"):
        if not isinstance(anchor.get(field), list):
            errors.append(f"{field} must be a list")
    if not isinstance(anchor.get("approval_state"), dict):
        errors.append("approval_state must be an object")
    for key in anchor:
        if str(key).lower() in DENIED_KEYS:
            errors.append(f"forbidden anchor key: {key}")
    digest = str(anchor.get("anchor_digest") or "")
    if not digest:
        errors.append("anchor_digest is required")
    elif digest != anchor_digest(anchor):
        errors.append("anchor_digest does not match anchor")
    return errors
