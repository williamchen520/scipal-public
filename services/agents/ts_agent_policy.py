"""Stage-scoped capability policy for the TS Agent tool surface.

This module is a policy table, not an execution engine. The SciPal tool
gateway remains responsible for authentication, approval and auditing.
"""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import STAGES

L0 = "L0"
L1 = "L1"
L2 = "L2"
L3 = "L3"
L4 = "L4"

TOOL_LEVELS: dict[str, str] = {
    "code.search": L0,
    "code.context": L0,
    "docs.search": L0,
    "literature.search": L0,
    "evidence.search": L0,
    "case.read": L0,
    "run.read": L0,
    "artifact.read": L0,
    "audit.read": L0,
    "approval.read": L0,
    "tool.read": L0,
    "workspace.read": L1,
    "workspace.write": L1,
    "sandbox.exec": L2,
    "sandbox.test": L2,
    "artifact.promote": L3,
    "proposal.review": L3,
    "approval.write": L4,
    "claim.mutate": L4,
    "tool_contract.release": L4,
}

PROVIDER_STAGE_TOOLS: dict[str, frozenset[str]] = {
    "plan": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "tool.read",
    }),
    "qc": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "artifact.read", "tool.read",
    }),
    "run": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "artifact.read", "tool.read",
    }),
    "interpret": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "artifact.read", "tool.read",
    }),
    "review": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "artifact.read",
        "audit.read", "approval.read", "tool.read",
    }),
    "code": frozenset({
        "code.search", "code.context", "docs.search", "literature.search",
        "evidence.search", "case.read", "run.read", "artifact.read", "tool.read",
        "workspace.read", "workspace.write", "sandbox.exec", "sandbox.test",
    }),
}
PROVIDER_FORBIDDEN_LEVELS = frozenset({L3, L4})


def allowed_tools(stage: str) -> list[str]:
    if stage not in STAGES:
        return []
    return sorted(PROVIDER_STAGE_TOOLS.get(stage, frozenset()))


def allowed_tool_levels(stage: str) -> list[str]:
    return sorted({TOOL_LEVELS[tool] for tool in allowed_tools(stage)})


def authorize_tool_call(stage: str, tool_id: str) -> dict[str, Any]:
    """Return a structured decision; unknown/authority tools are denied."""
    if stage not in STAGES:
        return {
            "allowed": False, "stage": stage, "tool_id": tool_id,
            "level": "", "reason": "unknown_stage",
        }
    level = TOOL_LEVELS.get(tool_id, "")
    if not level:
        return {
            "allowed": False, "stage": stage, "tool_id": tool_id,
            "level": "", "reason": "unknown_tool",
        }
    if level in PROVIDER_FORBIDDEN_LEVELS:
        return {
            "allowed": False, "stage": stage, "tool_id": tool_id,
            "level": level, "reason": "authority_level_forbidden",
        }
    if tool_id not in PROVIDER_STAGE_TOOLS.get(stage, frozenset()):
        return {
            "allowed": False, "stage": stage, "tool_id": tool_id,
            "level": level, "reason": "not_in_stage_allowlist",
        }
    return {
        "allowed": True, "stage": stage, "tool_id": tool_id,
        "level": level, "reason": "allowed",
    }
