"""Gateway-side human approval checks for TS Agent L3/L4 actions.

Provider policy still denies L3/L4. This helper is for the trusted SciPal
gateway to verify an existing human approval before executing such an action.
"""
from __future__ import annotations

from typing import Any

from services.agents.ts_agent_policy import authorize_tool_call
from services.governance.approvals import ApprovalError, ApprovalRegistry
from services.security.agent_authorization import (
    auth_required,
    authorize_actor_action,
    resolve_principal,
)

AUTHORITY_LEVELS = frozenset({"L3", "L4"})


def authorize_gateway_action(
    *,
    stage: str,
    tool_id: str,
    workspace_id: str,
    approval_id: str = "",
    action: str = "",
    target_type: str = "",
    target_id: str = "",
    target_digest: str = "",
    scope: str = "",
    approvals: Any = None,
    actor: str = "gateway",
    principal=None,
) -> dict[str, Any]:
    decision = authorize_tool_call(stage, tool_id)
    resolved_principal = resolve_principal(principal)
    if resolved_principal is None and auth_required():
        return {
            **decision,
            "allowed": False,
            "reason": "principal_required",
            "requires_human": False,
            "approval_used": False,
            "actor_kind": "",
        }
    if resolved_principal is not None:
        actor_decision = authorize_actor_action(
            resolved_principal,
            "tool.call",
            stage=stage,
            tool_id=tool_id,
            approval_id=approval_id,
        )
        if not actor_decision.get("allowed") and not (
            actor_decision.get("reason") == "authority_level_forbidden"
            and actor_decision.get("requires_human")
        ):
            return {
                **decision,
                "allowed": False,
                "reason": actor_decision["reason"],
                "requires_human": actor_decision.get("requires_human", False),
                "approval_used": False,
                "actor_kind": actor_decision.get("actor_kind", ""),
            }
    level = str(decision.get("level") or "")
    if decision.get("allowed"):
        return {
            **decision,
            "requires_human": False,
            "approval_used": False,
        }
    if level not in AUTHORITY_LEVELS:
        return {
            **decision,
            "requires_human": False,
            "approval_used": False,
        }
    if not str(approval_id or "").strip():
        return {
            **decision,
            "allowed": False,
            "requires_human": True,
            "reason": "human_approval_required",
            "approval_used": False,
        }
    registry = approvals or ApprovalRegistry()
    try:
        registry.use(
            approval_id,
            workspace_id=workspace_id,
            action=str(action or f"ts_agent.{tool_id}"),
            target_type=str(target_type or "ts_agent_tool"),
            target_id=str(target_id or tool_id),
            target_digest=str(target_digest or ""),
            scope=str(scope or ""),
            actor=actor,
        )
    except ApprovalError as exc:
        return {
            **decision,
            "allowed": False,
            "requires_human": True,
            "reason": exc.code,
            "approval_used": False,
        }
    return {
        "allowed": True,
        "stage": stage,
        "tool_id": tool_id,
        "level": level,
        "reason": "human_approved",
        "requires_human": False,
        "approval_used": True,
        "approval_id": str(approval_id),
    }
