"""A1 authorization policy core.

This module defines one decision interface for the authorization program:

    authorize(principal, action, resource) -> Decision

It is intentionally pure: it does not perform I/O, authenticate requests, or
mutate domain state. Route/service integration is a later stage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.tenancy.capabilities import (
    LEGACY_ROLE_MAP,
    ROLE_CAPABILITIES,
    Principal,
    normalize_role,
)
from services.tenancy.pg_service import ROLE_PERMISSIONS

POLICY = "rbac.legacy+capability.v1"

CANONICAL_ACTIONS = frozenset(
    {
        "read",
        "write",
        "review",
        "finalize",
        "publish",
        "release",
        "execute_run",
        "manage_members",
        "manage_workspace",
        "manage_tenant",
        "manage_plugin",
        "invoke_agent_tool",
        "export_data",
    }
)

LEGACY_ACTION_MAP = {
    "read_workspace": "read",
    "write_own": "write",
    "write_workspace": "write",
    "read_all": "read",
    "copy": "export_data",
    "manage_members": "manage_members",
    "manage_workspace": "manage_workspace",
    "review_evidence": "review",
    "finalize_review": "finalize",
}

CAPABILITY_ACTION_MAP = {
    "platform.tenant.manage": "manage_tenant",
    "platform.plugin.manage": "manage_plugin",
    "platform.federation.manage": "manage_workspace",
    "tenant.read": "read",
    "tenant.import": "write",
    "tenant.review": "review",
    "tenant.publish": "publish",
    "tenant.members.manage": "manage_members",
    "tenant.plugin.enable": "manage_plugin",
    "library.read": "read",
    "library.write": "write",
    "library.index": "write",
}

LIBRARY_ACTIONS = frozenset({"read", "write", "export_data"})
SUPPORTED_RESOURCES = frozenset({"platform", "tenant", "workspace", "library"})
_LEGACY_ROLE_BY_NORMALIZED = {value: key for key, value in LEGACY_ROLE_MAP.items()}


@dataclass(frozen=True)
class Resource:
    kind: str
    id: str = ""

    @classmethod
    def parse(cls, value: "Resource | str") -> "Resource":
        if isinstance(value, Resource):
            return value
        raw = str(value or "").strip()
        if raw == "platform":
            return cls("platform")
        for prefix, kind in (("tenant:", "tenant"), ("workspace:", "workspace"), ("library:", "library")):
            if raw.startswith(prefix) and raw[len(prefix):]:
                return cls(kind, raw[len(prefix):])
        raise ValueError(f"invalid resource scope: {raw!r}")

    def as_string(self) -> str:
        return self.kind if not self.id else f"{self.kind}:{self.id}"


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    policy: str
    actor: str
    action: str
    resource: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "policy": self.policy,
            "actor": self.actor,
            "action": self.action,
            "resource": self.resource,
        }


class AuthorizationDenied(PermissionError):
    """A policy decision rejected the current principal."""

    def __init__(self, decision: Decision) -> None:
        self.decision = decision
        super().__init__(f"{decision.reason}: {decision.action} on {decision.resource}")


def resolve_action(action: Any) -> str | None:
    """Resolve canonical actions plus legacy and capability aliases."""
    value = str(action or "").strip()
    if value in CANONICAL_ACTIONS:
        return value
    if value in LEGACY_ACTION_MAP:
        return LEGACY_ACTION_MAP[value]
    if value in CAPABILITY_ACTION_MAP:
        return CAPABILITY_ACTION_MAP[value]
    return None


def _role_for(principal: Principal, resource: Resource) -> str:
    if resource.kind in {"tenant", "workspace"}:
        return str(principal.memberships.get(resource.id) or "")
    if resource.kind == "library":
        tenant_id = str(principal.library_tenants.get(resource.id) or "")
        return str(principal.memberships.get(tenant_id) or "")
    return ""


def _actions_for_role(role: str, *, legacy_only: bool = False) -> set[str]:
    normalized = normalize_role(role)
    legacy_role = _LEGACY_ROLE_BY_NORMALIZED.get(normalized, normalized)
    permissions = ROLE_PERMISSIONS.get(legacy_role, set())
    actions = {
        LEGACY_ACTION_MAP[action]
        for action in permissions
        if action in LEGACY_ACTION_MAP
    }
    if not legacy_only:
        actions.update(
            CAPABILITY_ACTION_MAP[capability]
            for capability in ROLE_CAPABILITIES.get(normalized, frozenset())
            if capability in CAPABILITY_ACTION_MAP
        )
        # Canonical actions that have no one-to-one legacy action name.
        if "write_own" in permissions:
            actions.add("execute_run")
        if "finalize_review" in permissions:
            actions.add("release")
    return actions


def effective_actions(
    principal: Principal, resource: Resource, *, legacy_only: bool = False,
) -> frozenset[str]:
    if resource.kind == "platform":
        if principal.platform_role != "platform_owner":
            return frozenset()
        actions = _actions_for_role("platform_owner", legacy_only=legacy_only)
        return frozenset(actions)
    if resource.kind in {"tenant", "workspace", "library"}:
        role = _role_for(principal, resource)
        if not role:
            return frozenset()
        actions = _actions_for_role(role, legacy_only=legacy_only)
        if resource.kind == "library":
            actions &= LIBRARY_ACTIONS
        return frozenset(actions)
    return frozenset()


def authorize(
    principal: Principal | None, action: Any, resource: Resource | str, *,
    legacy_only: bool = False,
) -> Decision:
    """Evaluate one action/resource decision without side effects."""
    actor = str(getattr(principal, "user_id", "") or "")
    raw_action = str(action or "")
    try:
        parsed = Resource.parse(resource)
    except ValueError:
        return Decision(False, "invalid_resource", POLICY, actor, raw_action, str(resource or ""))
    if parsed.kind not in SUPPORTED_RESOURCES:
        return Decision(False, "unknown_resource", POLICY, actor, raw_action, parsed.as_string())
    canonical = resolve_action(action)
    if canonical is None:
        return Decision(False, "unknown_action", POLICY, actor, raw_action, parsed.as_string())
    if principal is None:
        return Decision(False, "missing_principal", POLICY, "", canonical, parsed.as_string())
    actions = effective_actions(principal, parsed, legacy_only=legacy_only)
    if not actions:
        reason = "missing_membership" if parsed.kind != "platform" else "role_denied"
        return Decision(False, reason, POLICY, actor, canonical, parsed.as_string())
    if canonical not in actions:
        return Decision(False, "role_denied", POLICY, actor, canonical, parsed.as_string())
    return Decision(True, "allowed", POLICY, actor, canonical, parsed.as_string())


def require_authorization(principal: Principal | None, action: Any, resource: Resource | str) -> Decision:
    """Raise AuthorizationDenied unless the policy explicitly allows the decision."""
    decision = authorize(principal, action, resource)
    if not decision.allowed:
        raise AuthorizationDenied(decision)
    return decision


def action_aliases() -> dict[str, str]:
    """Return the explicit legacy/capability alias table for migration review."""
    return {**LEGACY_ACTION_MAP, **CAPABILITY_ACTION_MAP}


def legacy_actions_for_role(role: str) -> list[str]:
    """Return legacy action names through the one role/capability source."""
    normalized = normalize_role(role)
    legacy_role = _LEGACY_ROLE_BY_NORMALIZED.get(normalized, normalized)
    return sorted(ROLE_PERMISSIONS.get(legacy_role, set()))
