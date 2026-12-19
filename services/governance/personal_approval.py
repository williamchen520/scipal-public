"""P1.1: explicit Personal owner self-approval marker and audit fields."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.governance.audit import AuditEvent, new_event

SELF_APPROVABLE_ACTIONS = {
    "agent_task.approve": "approve a waiting human decision",
    "code.derivation.freeze": "freeze an attested code derivation",
    "tool.release.approve": "approve a tool release",
    "tool.release.retire": "retire a tool release",
}
AGENT_ACTORS = {"agent", "assistant", "plugin", "system", "runtime", "worker", "dsh"}


def actor_is_human(actor: str) -> bool:
    value = (actor or "").strip().lower()
    if not value or value in AGENT_ACTORS:
        return False
    return not value.startswith(("agent:", "plugin:", "system:"))


def is_self_approvable(action: str) -> bool:
    return action in SELF_APPROVABLE_ACTIONS


@dataclass(frozen=True)
class PersonalSelfApproval:
    actor: str
    action: str
    target: str
    workspace_id: str = "default"
    task_id: str = ""
    decision_id: str = ""

    def audit_metadata(self) -> dict[str, Any]:
        return {
            "personal_self_approval": True,
            "self_approval_scope": "personal_owner",
            "self_approval_action": self.action,
            "self_approval_actor": self.actor,
            "decision_id": self.decision_id,
        }


def self_approval_event(
    *,
    actor: str,
    action: str,
    target: str,
    workspace_id: str = "default",
    task_id: str = "",
    run_id: str = "",
    correlation_id: str = "",
    decision_id: str = "",
) -> AuditEvent:
    if not actor_is_human(actor):
        raise ValueError("agent actor cannot self-approve")
    if not is_self_approvable(action):
        raise ValueError(f"action is not self-approvable: {action}")
    if not target:
        raise ValueError("self-approval target is required")
    marker = PersonalSelfApproval(
        actor=actor, action=action, target=target,
        workspace_id=workspace_id, task_id=task_id, decision_id=decision_id,
    )
    return new_event(
        workspace_id=workspace_id,
        aggregate_type="human_decision",
        aggregate_id=target,
        action=action,
        result="approved",
        actor_id=actor,
        task_id=task_id,
        run_id=run_id,
        correlation_id=correlation_id,
        reason="personal_self_approval",
        metadata=marker.audit_metadata(),
    )
