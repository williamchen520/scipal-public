"""In-memory project store for tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from services.tenancy.permissions import audit, pi_can_copy
from services.tenancy.service import get_membership, get_user


STATUSES = ("planning", "active", "paused", "completed", "archived")
_STATE: dict[str, dict] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _state(db_path) -> dict:
    return _STATE.setdefault(str(Path(db_path)), {"projects": {}, "members": {}})


def _workspace_role(workspace_id: str, user_id: str, db_path) -> str | None:
    membership = get_membership(workspace_id, user_id, db_path=db_path)
    return membership.role if membership else None


def _project_role(project_id: str, user_id: str, db_path) -> str | None:
    return _state(db_path)["members"].get((project_id, user_id))


def _can_see_all(role: str | None) -> bool:
    return role in {"owner", "pi"}


def _project_copy(project: dict) -> dict:
    return dict(project)


def list_projects(workspace_id: str, user_id: str, *, db_path="unused") -> list[dict]:
    role = _workspace_role(workspace_id, user_id, db_path)
    if not role:
        return []
    state = _state(db_path)
    rows = []
    for project in state["projects"].values():
        if project["workspace_id"] != workspace_id:
            continue
        if _can_see_all(role) or (project["project_id"], user_id) in state["members"]:
            rows.append(_project_copy(project))
    return sorted(rows, key=lambda row: (row["updated_at"], row["project_id"]), reverse=True)


def get_project(
    project_id: str, workspace_id: str, user_id: str, *, db_path="unused"
) -> dict | None:
    role = _workspace_role(workspace_id, user_id, db_path)
    if not role:
        return None
    project = _state(db_path)["projects"].get(project_id)
    if not project or project["workspace_id"] != workspace_id:
        return None
    if not _can_see_all(role) and not _project_role(project_id, user_id, db_path):
        return None
    data = _project_copy(project)
    data["members"] = []
    for (pid, member_id), member_role in _state(db_path)["members"].items():
        if pid != project_id:
            continue
        user = get_user(member_id, db_path=db_path)
        data["members"].append(
            {
                "user_id": member_id,
                "username": (user or {}).get("username", member_id),
                "role": member_role,
            }
        )
    return data


def create_project(
    workspace_id: str,
    owner_user_id: str,
    name: str,
    description: str = "",
    *,
    status: str = "active",
    db_path="unused",
) -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("name is required")
    if status not in STATUSES:
        raise ValueError("invalid status")
    if not _workspace_role(workspace_id, owner_user_id, db_path):
        raise PermissionError("workspace access denied")
    state = _state(db_path)
    project_id = f"project_{uuid.uuid4().hex}"
    now = _now()
    state["projects"][project_id] = {
        "project_id": project_id,
        "workspace_id": workspace_id,
        "owner_user_id": owner_user_id,
        "name": name,
        "description": description,
        "status": status,
        "data_class": "internal",
        "copied_from": None,
        "created_at": now,
        "updated_at": now,
    }
    state["members"][(project_id, owner_user_id)] = "owner"
    return get_project(project_id, workspace_id, owner_user_id, db_path=db_path) or {}


def update_project(
    project_id: str,
    workspace_id: str,
    user_id: str,
    *,
    name: str | None = None,
    description: str | None = None,
    status: str | None = None,
    db_path="unused",
) -> dict | None:
    project = _state(db_path)["projects"].get(project_id)
    if not project or project["workspace_id"] != workspace_id:
        return None
    workspace_role = _workspace_role(workspace_id, user_id, db_path)
    if workspace_role != "owner" and _project_role(project_id, user_id, db_path) != "owner":
        return None
    if name is not None:
        if not name.strip():
            raise ValueError("name is required")
        project["name"] = name.strip()
    if description is not None:
        project["description"] = description
    if status is not None:
        if status not in STATUSES:
            raise ValueError("invalid status")
        project["status"] = status
    project["updated_at"] = _now()
    return get_project(project_id, workspace_id, user_id, db_path=db_path)


def add_member(
    project_id: str,
    workspace_id: str,
    actor_user_id: str,
    target_user_id: str,
    role: str = "member",
    *,
    db_path="unused",
) -> dict | None:
    if role not in {"owner", "member", "viewer"}:
        raise ValueError("invalid role")
    project = _state(db_path)["projects"].get(project_id)
    if not project or project["workspace_id"] != workspace_id:
        return None
    if _project_role(project_id, actor_user_id, db_path) != "owner":
        return None
    if not _workspace_role(workspace_id, target_user_id, db_path):
        raise ValueError("target user is not in workspace")
    _state(db_path)["members"][(project_id, target_user_id)] = role
    return {"project_id": project_id, "user_id": target_user_id, "role": role}


def copy_project(
    project_id: str,
    workspace_id: str,
    actor_user_id: str,
    *,
    db_path="unused",
) -> dict | None:
    role = _workspace_role(workspace_id, actor_user_id, db_path)
    if role not in {"owner", "pi"}:
        return None
    state = _state(db_path)
    source = state["projects"].get(project_id)
    if not source or source["workspace_id"] != workspace_id:
        return None
    if role == "pi" and not pi_can_copy(source["data_class"]):
        return None
    new_id = f"project_{uuid.uuid4().hex}"
    now = _now()
    state["projects"][new_id] = {
        "project_id": new_id,
        "workspace_id": workspace_id,
        "owner_user_id": actor_user_id,
        "name": f"Copy of {source['name']}",
        "description": source["description"] or "",
        "status": "planning",
        "data_class": source["data_class"],
        "copied_from": project_id,
        "created_at": now,
        "updated_at": now,
    }
    state["members"][(new_id, actor_user_id)] = "owner"
    audit(
        workspace_id,
        actor_user_id,
        "pi.copy" if role == "pi" else "project.copy",
        target=new_id,
        detail=f"source={project_id}",
        db_path=db_path,
    )
    return get_project(new_id, workspace_id, actor_user_id, db_path=db_path)


def remove_member(
    project_id: str,
    workspace_id: str,
    actor_user_id: str,
    target_user_id: str,
    *,
    db_path="unused",
) -> dict | None:
    project = _state(db_path)["projects"].get(project_id)
    if not project or project["workspace_id"] != workspace_id:
        return None
    if _project_role(project_id, actor_user_id, db_path) != "owner":
        return None
    role = _state(db_path)["members"].get((project_id, target_user_id))
    if role is None:
        raise ValueError("target user is not a project member")
    if role == "owner":
        owners = sum(
            1
            for (pid, _uid), member_role in _state(db_path)["members"].items()
            if pid == project_id and member_role == "owner"
        )
        if owners <= 1:
            raise ValueError("cannot remove the last owner")
    del _state(db_path)["members"][(project_id, target_user_id)]
    return {"project_id": project_id, "user_id": target_user_id, "removed": True}


def set_data_class(project_id: str, data_class: str, *, db_path) -> None:
    project = _state(db_path)["projects"].get(project_id)
    if project:
        project["data_class"] = data_class
        project["updated_at"] = _now()


class MemoryProjects:
    """Test adapter exposing the same methods as pg_service."""

    def __init__(self, db_path):
        self.db_path = db_path

    def list_projects(self, workspace_id, user_id):
        return list_projects(workspace_id, user_id, db_path=self.db_path)

    def get_project(self, project_id, workspace_id, user_id):
        return get_project(project_id, workspace_id, user_id, db_path=self.db_path)

    def create_project(self, workspace_id, user_id, name, description, *, status="active"):
        return create_project(
            workspace_id, user_id, name, description, status=status, db_path=self.db_path
        )

    def update_project(self, project_id, workspace_id, user_id, *, name=None, description=None, status=None):
        return update_project(
            project_id,
            workspace_id,
            user_id,
            name=name,
            description=description,
            status=status,
            db_path=self.db_path,
        )

    def add_member(self, project_id, workspace_id, user_id, target_user_id, role):
        return add_member(
            project_id, workspace_id, user_id, target_user_id, role, db_path=self.db_path
        )

    def remove_member(self, project_id, workspace_id, actor_user_id, target_user_id):
        return remove_member(
            project_id,
            workspace_id,
            actor_user_id,
            target_user_id,
            db_path=self.db_path,
        )

    def copy_project(self, project_id, workspace_id, user_id):
        return copy_project(project_id, workspace_id, user_id, db_path=self.db_path)
