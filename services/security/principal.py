"""Request-scoped principal for HTTP authorization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import g


@dataclass(frozen=True)
class Principal:
    user_id: str
    workspace_id: str = "ws_default"
    roles: tuple[str, ...] = ()
    kind: str = "user"
    owner: str = ""


def current() -> Principal | None:
    return getattr(g, "principal", None)


def set_current(principal: Principal) -> Principal:
    g.principal = principal
    g.owner = principal.owner or principal.user_id
    return principal


def from_api_token(value: Any, *, default_workspace: str = "ws_default") -> Principal | None:
    """Accept the legacy string mapping or a full token object."""
    if isinstance(value, str):
        value = {"user_id": value}
    if not isinstance(value, dict):
        return None
    user_id = str(value.get("user_id") or value.get("owner") or "").strip()
    if not user_id:
        return None
    return Principal(
        user_id=user_id,
        workspace_id=str(value.get("workspace_id") or default_workspace),
        roles=tuple(str(role) for role in (value.get("roles") or ())),
        kind=str(value.get("kind") or "service"),
        owner=user_id,
    )
