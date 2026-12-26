"""A4 object-level ACL for ownership, workspace and visibility checks."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterable

from services.security.principal import Principal

WRITE_ACTIONS = frozenset({"write", "review", "finalize", "publish", "release"})
READ_ACTIONS = frozenset({"read"})
VISIBILITIES = frozenset({"private", "workspace", "public"})


@dataclass(frozen=True)
class ObjectRef:
    resource_type: str
    resource_id: str
    workspace_id: str = ""
    owner_id: str = ""
    visibility: str = "private"


@dataclass(frozen=True)
class ObjectDecision:
    allowed: bool
    reason: str
    actor: str
    action: str
    resource: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "actor": self.actor,
            "action": self.action,
            "resource": self.resource,
        }


def _auth_required() -> bool:
    raw = os.environ.get("SCIPAL_AUTH_REQUIRED", "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def _resource(obj: ObjectRef) -> str:
    return f"{obj.resource_type}:{obj.resource_id}"


def authorize_object(principal: Principal | None, action: str, obj: ObjectRef) -> ObjectDecision:
    """Default-deny object decision with owner/workspace/visibility semantics."""
    actor = getattr(principal, "user_id", "") or ""
    canonical = str(action or "read")
    resource = _resource(obj)
    if canonical not in READ_ACTIONS | WRITE_ACTIONS:
        return ObjectDecision(False, "unknown_action", actor, canonical, resource)
    if obj.visibility not in VISIBILITIES:
        return ObjectDecision(False, "unknown_visibility", actor, canonical, resource)
    if principal is None:
        if not _auth_required():
            return ObjectDecision(True, "local_auth_disabled", actor, canonical, resource)
        return ObjectDecision(False, "missing_principal", actor, canonical, resource)
    if obj.workspace_id and principal.workspace_id and obj.workspace_id != principal.workspace_id:
        return ObjectDecision(False, "cross_workspace", actor, canonical, resource)
    owner = str(obj.owner_id or "")
    local_owner = principal.user_id == "local" and owner in {"", "human", "local"}
    if owner and principal.kind == "user" and principal.user_id != owner and not local_owner:
        if canonical in READ_ACTIONS and obj.visibility in {"workspace", "public"}:
            return ObjectDecision(True, "visible_in_workspace", actor, canonical, resource)
        return ObjectDecision(False, "owner_mismatch", actor, canonical, resource)
    if canonical in WRITE_ACTIONS and owner and principal.kind == "user" and principal.user_id != owner and not local_owner:
        return ObjectDecision(False, "owner_mismatch", actor, canonical, resource)
    if canonical in READ_ACTIONS and obj.visibility == "private" and owner and principal.kind == "user" and principal.user_id != owner and not local_owner:
        return ObjectDecision(False, "private_object", actor, canonical, resource)
    return ObjectDecision(True, "allowed", actor, canonical, resource)


def visible_rows(
    principal: Principal | None,
    rows: Iterable[dict[str, Any]],
    *,
    resource_type: str,
    workspace_key: str = "workspace_id",
    owner_key: str = "owner_id",
    visibility_key: str = "visibility",
    action: str = "read",
    default_visibility: str = "private",
) -> list[dict[str, Any]]:
    """Apply the same object policy to list results."""
    result = []
    for row in rows:
        obj = ObjectRef(
            resource_type=resource_type,
            resource_id=str(row.get("id") or row.get("claim_id") or row.get("artifact_id") or ""),
            workspace_id=str(row.get(workspace_key) or ""),
            owner_id=str(row.get(owner_key) or ""),
            visibility=str(row.get(visibility_key) or default_visibility),
        )
        if authorize_object(principal, action, obj).allowed:
            result.append(row)
    return result
