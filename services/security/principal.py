"""Request-scoped principal for HTTP authorization."""
from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Any

from flask import g

_SCOPE_PRINCIPAL: ContextVar["Principal | None"] = ContextVar("scipal_principal", default=None)
logger = logging.getLogger(__name__)


class PrincipalRequired(PermissionError):
    """A sensitive operation was attempted without an explicit principal."""


@dataclass(frozen=True)
class Principal:
    user_id: str
    workspace_id: str = "ws_default"
    roles: tuple[str, ...] = ()
    kind: str = "user"
    owner: str = ""


def current() -> Principal | None:
    try:
        value = getattr(g, "principal", None)
    except RuntimeError:
        value = None
    if value is not None:
        return value
    return _SCOPE_PRINCIPAL.get()


def set_current(principal: Principal) -> Principal:
    g.principal = principal
    g.owner = principal.owner or principal.user_id
    return principal


@contextmanager
def bind_principal(principal: Principal):
    """Propagate a principal into a worker/MCP execution context."""
    token = _SCOPE_PRINCIPAL.set(principal)
    try:
        yield principal
    finally:
        _SCOPE_PRINCIPAL.reset(token)


def require_principal() -> Principal:
    principal = current()
    if principal is None:
        raise PrincipalRequired("principal required for sensitive operation")
    return principal


def with_workspace_membership(
    principal: Principal,
    workspace_id: str | None = None,
) -> Principal:
    """Bind a request principal to a workspace with fresh membership roles.

    Session roles and token-supplied roles are not authoritative for interactive
    users or internal agents.  Their role must be resolved from the tenancy
    store for the workspace being acted on.  Service/worker token principals keep
    their bound roles only in their own workspace.
    """
    target = str(workspace_id or principal.workspace_id or "ws_default")
    if principal.kind not in {"user", "agent"}:
        if target == principal.workspace_id:
            return principal
        return replace(principal, workspace_id=target, roles=())
    membership = None
    try:
        from services.tenancy import get_membership

        membership = get_membership(target, principal.user_id)
    except Exception:  # noqa: BLE001 - fail closed when membership cannot be read
        logger.warning(
            "membership lookup failed for workspace authorization",
            exc_info=True,
        )
    role = ""
    if membership is not None and str(getattr(membership, "status", "active")) == "active":
        role = str(getattr(membership, "role", "") or "").strip()
    return replace(principal, workspace_id=target, roles=(role,) if role else ())


def _auth_required() -> bool:
    raw = os.environ.get("SCIPAL_AUTH_REQUIRED", "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def actor_for_write(default: str = "human") -> str:
    """Return the authenticated actor; only auth-disabled local mode gets a fallback."""
    principal = current()
    if principal is not None:
        return principal.user_id
    if _auth_required():
        raise PrincipalRequired("anonymous sensitive operation is forbidden")
    return default


def policy_principal(principal: Principal | None = None):
    """Adapt the request principal to the A1 policy principal."""
    from services.tenancy.capabilities import Principal as PolicyPrincipal, normalize_role

    value = principal or require_principal()
    roles = [normalize_role(role) for role in value.roles]
    memberships = {}
    if value.workspace_id and roles:
        memberships[value.workspace_id] = roles[0]
    platform_role = "platform_owner" if "platform_owner" in roles else None
    return PolicyPrincipal(
        user_id=value.user_id,
        platform_role=platform_role,
        memberships=memberships,
    )


def from_api_token(value: Any, *, default_workspace: str = "ws_default") -> Principal | None:
    """Accept the legacy string mapping or a full token object."""
    if isinstance(value, str):
        value = {"user_id": value}
    if not isinstance(value, dict):
        return None
    user_id = str(value.get("user_id") or value.get("owner") or "").strip()
    if not user_id:
        return None
    kind = str(value.get("kind") or "service").strip().lower()
    if kind == "user":
        logger.warning("API token kind=user is not accepted; treating it as service")
        kind = "service"
    return Principal(
        user_id=user_id,
        workspace_id=str(value.get("workspace_id") or default_workspace),
        roles=tuple(str(role) for role in (value.get("roles") or ())),
        kind=kind,
        owner=user_id,
    )
