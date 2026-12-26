"""In-memory tenancy provider for tests."""

from __future__ import annotations

import uuid
import re
from typing import Any

from services.tenancy.pg_service import (
    ACTIONS,
    DEFAULT_WORKSPACE_ID,
    Membership,
    TenancyError,
    hash_password,
    verify_password,
)
from services.tenancy.roles import ROLES


_STATE: dict[str, dict[str, dict]] = {}
USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$")


def _state(db_path) -> dict[str, dict]:
    key = str(db_path)
    return _STATE.setdefault(
        key,
        {"users": {}, "workspaces": {}, "members": {}, "user_order": [], "workspace_order": []},
    )


def create_user(
    username: str,
    password: str,
    *,
    email: str | None = None,
    display_name: str | None = None,
    is_admin: bool = False,
    db_path: str = "unused",
) -> dict[str, Any]:
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise TenancyError("username must be 3-64 characters: letters, digits, _ . -")
    if email and "@" not in email:
        raise TenancyError("invalid email")
    state = _state(db_path)
    if any(user["username"] == username for user in state["users"].values()):
        raise TenancyError("username already exists")
    user_id = f"user_{uuid.uuid4().hex}"
    digest = hash_password(password)
    state["users"][user_id] = {
        "user_id": user_id,
        "username": username,
        "email": email,
        "display_name": display_name or username,
        "password_hash": digest,
        "status": "active",
        "is_admin": bool(is_admin),
    }
    state["user_order"].append(user_id)
    return {
        "user_id": user_id,
        "username": username,
        "email": email,
        "display_name": display_name or username,
        "is_admin": bool(is_admin),
    }


def authenticate(username: str, password: str, *, db_path: str = "unused") -> dict[str, Any] | None:
    state = _state(db_path)
    user = next(
        (row for row in state["users"].values() if row["username"] == (username or "").strip()),
        None,
    )
    if not user or user["status"] != "active" or not verify_password(password, user["password_hash"]):
        return None
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "email": user["email"],
        "display_name": user["display_name"],
        "is_admin": user["is_admin"],
    }


def bootstrap_default_workspace(*, db_path: str = "unused") -> dict[str, Any]:
    state = _state(db_path)
    if DEFAULT_WORKSPACE_ID in state["workspaces"]:
        owner = state["workspaces"][DEFAULT_WORKSPACE_ID]["owner_user_id"]
        created = False
    else:
        if not state["user_order"]:
            owner = "user_local"
            state["users"][owner] = {
                "user_id": owner,
                "username": "local",
                "email": None,
                "display_name": "Local user",
                "password_hash": None,
                "status": "pending",
                "is_admin": False,
            }
            state["user_order"].append(owner)
        else:
            owner = state["user_order"][0]
        state["workspaces"][DEFAULT_WORKSPACE_ID] = {
            "workspace_id": DEFAULT_WORKSPACE_ID,
            "name": "Default workspace",
            "owner_user_id": owner,
        }
        state["workspace_order"].append(DEFAULT_WORKSPACE_ID)
        created = True
    for user_id in state["user_order"]:
        role = "owner" if user_id == owner else "member"
        state["members"].setdefault((DEFAULT_WORKSPACE_ID, user_id), role)
    return {"workspace_id": DEFAULT_WORKSPACE_ID, "owner_user_id": owner, "created": created}


def create_workspace(
    name: str,
    owner_user_id: str,
    *,
    workspace_id: str | None = None,
    db_path: str = "unused",
) -> dict[str, Any]:
    name = (name or "").strip()
    if not name:
        raise TenancyError("workspace name is required")
    state = _state(db_path)
    if owner_user_id not in state["users"]:
        raise TenancyError("owner user does not exist")
    wid = workspace_id or f"ws_{uuid.uuid4().hex}"
    if wid in state["workspaces"]:
        raise TenancyError("workspace already exists")
    state["workspaces"][wid] = {
        "workspace_id": wid,
        "name": name,
        "owner_user_id": owner_user_id,
    }
    state["workspace_order"].append(wid)
    state["members"][(wid, owner_user_id)] = "owner"
    return {"workspace_id": wid, "name": name, "owner_user_id": owner_user_id}


def add_member(
    workspace_id: str,
    user_id: str,
    role: str,
    *,
    actor_user_id: str | None = None,
    db_path: str = "unused",
) -> Membership:
    if role not in set(ROLES):
        raise TenancyError(f"invalid role: {role}")
    state = _state(db_path)
    if workspace_id not in state["workspaces"]:
        raise TenancyError("workspace does not exist")
    if user_id not in state["users"]:
        raise TenancyError("user does not exist")
    state["members"][(workspace_id, user_id)] = role
    return Membership(workspace_id, user_id, role, "active")


def get_membership(workspace_id: str, user_id: str, *, db_path: str = "unused") -> Membership | None:
    role = _state(db_path)["members"].get((workspace_id, user_id))
    if role is None:
        return None
    return Membership(workspace_id, user_id, role, "active")


def list_members(workspace_id: str, *, db_path: str = "unused") -> list[dict[str, Any]]:
    state = _state(db_path)
    rows = []
    for (wid, user_id), role in state["members"].items():
        if wid != workspace_id:
            continue
        user = state["users"].get(user_id)
        if user:
            rows.append(
                {
                    "user_id": user_id,
                    "username": user["username"],
                    "display_name": user["display_name"],
                    "role": role,
                    "status": "active",
                }
            )
    return sorted(rows, key=lambda row: row["username"])


def list_workspaces(user_id: str, *, db_path: str = "unused") -> list[dict[str, Any]]:
    state = _state(db_path)
    rows = []
    for wid in state["workspace_order"]:
        if state["members"].get((wid, user_id)) is None:
            continue
        workspace = state["workspaces"][wid]
        rows.append({**workspace, "role": state["members"][(wid, user_id)]})
    return rows


def get_user_by_username(username: str, *, db_path: str = "unused") -> dict[str, Any] | None:
    user = next(
        (row for row in _state(db_path)["users"].values() if row["username"] == (username or "").strip()),
        None,
    )
    if not user:
        return None
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "status": user["status"],
    }


def get_password_hash(user_id: str, *, db_path: str = "unused") -> str | None:
    user = _state(db_path)["users"].get(user_id)
    return user["password_hash"] if user else None


def get_user(user_id: str, *, db_path: str = "unused") -> dict[str, Any] | None:
    user = _state(db_path)["users"].get(user_id)
    if not user:
        return None
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "email": user["email"],
        "status": user["status"],
        "is_admin": user["is_admin"],
    }


def authorize(
    user_id: str,
    workspace_id: str,
    action: str,
    *,
    db_path: str = "unused",
) -> bool:
    from services.security.authorization import resolve_action

    if action not in ACTIONS and resolve_action(action) is None:
        raise TenancyError(f"unknown action: {action}")
    membership = get_membership(workspace_id, user_id, db_path=db_path)
    if not membership:
        return False
    from services.security.authorization import authorize as policy_authorize
    from services.security.authorization import legacy_actions_for_role
    from services.tenancy.capabilities import Principal

    decision = policy_authorize(
        Principal(user_id=user_id, memberships={workspace_id: membership.role}),
        action,
        f"workspace:{workspace_id}",
        legacy_only=True,
    )
    if action in ACTIONS:
        return decision.allowed and action in legacy_actions_for_role(membership.role)
    return decision.allowed
