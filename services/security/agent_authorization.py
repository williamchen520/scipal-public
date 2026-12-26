"""A6 actor-kind policy for agents, tools, plugins and workers.

This layer answers "may this kind of actor perform this class of action?".
It is deliberately separate from RBAC (A3), object ACL (A4) and human
approval binding (A5); those remain independently required.
"""

from __future__ import annotations

import os
from typing import Any

from services.agents.ts_agent_policy import authorize_tool_call

AGENT_KINDS = frozenset({"agent", "plugin", "worker", "service"})

HUMAN_ONLY_ACTIONS = frozenset(
    {
        "manage_members",
        "manage_workspace",
        "manage_tenant",
        "manage_plugin",
        "publish",
        "release",
        "finalize",
        "approve",
        "tool_contract.release",
        "tool.release.approve",
        "tool.release.retire",
        "code.derivation.freeze",
        "agent_task.approve",
        "approval.write",
        "claim.mutate",
        "proposal.review",
    }
)

AGENT_ALLOWED_ACTIONS = frozenset(
    {
        "read",
        "search",
        "code.search",
        "code.context",
        "docs.search",
        "literature.search",
        "evidence.search",
        "case.read",
        "run.read",
        "artifact.read",
        "audit.read",
        "approval.read",
        "tool.read",
        "workspace.read",
        "workspace.write",
        "sandbox.exec",
        "sandbox.test",
        "plugin.run",
        "worker.execute",
        "tool.call",
    }
)

ACTION_ALIASES = {
    "tool.contract.create": "workspace.write",
    "tool.contract.approve": "tool_contract.release",
    "tool.release.create": "workspace.write",
    "plugin.execute": "plugin.run",
    "worker.run": "worker.execute",
}


def auth_required() -> bool:
    raw = os.environ.get("SCIPAL_AUTH_REQUIRED", "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def resolve_principal(principal):
    """Use an explicit principal, else the request/worker context principal."""
    if principal is not None:
        return principal
    from services.security.principal import current

    return current()


def canonical_action(action: str) -> str:
    value = str(action or "").strip()
    return ACTION_ALIASES.get(value, value)


def authorize_actor_action(
    principal,
    action: str,
    *,
    stage: str = "",
    tool_id: str = "",
    approval_id: str = "",
) -> dict[str, Any]:
    """Default-deny actor-kind decision with no agent privilege escalation."""
    if principal is None:
        return {
            "allowed": False,
            "reason": "principal_required",
            "action": canonical_action(action),
            "actor_kind": "",
            "requires_human": False,
        }
    actor_kind = str(getattr(principal, "kind", "") or "user")
    canonical = canonical_action(action)
    base = {
        "action": canonical,
        "actor_kind": actor_kind,
        "requires_human": False,
        "approval_id_present": bool(approval_id),
    }
    if tool_id:
        decision = authorize_tool_call(stage, tool_id)
        if not decision.get("allowed"):
            return {
                **base,
                "allowed": False,
                "reason": str(decision.get("reason") or "tool_denied"),
                "requires_human": decision.get("reason") == "authority_level_forbidden",
                "tool_id": tool_id,
                "level": decision.get("level", ""),
            }
        if actor_kind in AGENT_KINDS and decision.get("level") in {"L3", "L4"}:
            return {
                **base,
                "allowed": False,
                "reason": "agent_authority_forbidden",
                "requires_human": True,
                "tool_id": tool_id,
                "level": decision.get("level", ""),
            }
        return {
            **base,
            "allowed": True,
            "reason": "allowed",
            "tool_id": tool_id,
            "level": decision.get("level", ""),
        }
    if canonical in HUMAN_ONLY_ACTIONS:
        if actor_kind != "user":
            return {
                **base,
                "allowed": False,
                "reason": "human_only_action",
                "requires_human": True,
            }
        return {**base, "allowed": True, "reason": "human_allowed"}
    if actor_kind == "user":
        return {**base, "allowed": True, "reason": "human_allowed"}
    if canonical in AGENT_ALLOWED_ACTIONS:
        return {**base, "allowed": True, "reason": "agent_allowed"}
    return {**base, "allowed": False, "reason": "agent_action_denied"}
