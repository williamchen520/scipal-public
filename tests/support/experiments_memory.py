"""In-memory experiment store for tests."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from services.experiments.model import ProtocolNotFound, STATUSES
from services.tenancy.permissions import audit
from services.tenancy.service import get_password_hash, get_membership, verify_password
from tests.support.projects_memory import get_project
from tests.support.protocol_memory import protocol_exists


REQUEST_STATUSES = ("pending", "approved", "denied", "expired", "revoked")
_STATE: dict[str, dict] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _state(db_path) -> dict:
    return _STATE.setdefault(
        str(Path(db_path)),
        {
            "experiments": {},
            "revisions": {},
            "audit": {},
            "requests": {},
            "signatures": {},
            "audit_next": 1,
        },
    )


def _workspace_role(workspace_id: str, user_id: str, db_path) -> str | None:
    membership = get_membership(workspace_id, user_id, db_path=db_path)
    return membership.role if membership else None


def _project_access(project_id: str, workspace_id: str, user_id: str, db_path) -> bool:
    return bool(get_project(project_id, workspace_id, user_id, db_path=db_path))


def _write_audit(
    state: dict, experiment_id: str, workspace_id: str, actor: str, action: str,
    revision: int | None = None, detail: str | None = None,
) -> None:
    state["audit"].setdefault(experiment_id, []).append(
        {
            "id": state["audit_next"],
            "experiment_id": experiment_id,
            "workspace_id": workspace_id,
            "actor_user_id": actor,
            "action": action,
            "revision": revision,
            "detail": detail,
            "created_at": _now().isoformat(),
        }
    )
    state["audit_next"] += 1


def _snapshot(row: dict) -> dict:
    return {
        "title": row["title"],
        "status": row["status"],
        "protocol_id": row["protocol_id"],
        "protocol_version": row["protocol_version"],
        "content": row["content"],
    }


def _revision_hash(snapshot: dict) -> str:
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _active_approval(state: dict, experiment_id: str, workspace_id: str, user_id: str):
    now = _now().isoformat()
    matches = [
        row
        for row in state["requests"].values()
        if row["experiment_id"] == experiment_id
        and row["workspace_id"] == workspace_id
        and row["requester_user_id"] == user_id
        and row["status"] == "approved"
        and row["expires_at"]
        and row["expires_at"] > now
    ]
    return matches[-1] if matches else None


def list_experiments(project_id: str, workspace_id: str, user_id: str, *, db_path="unused"):
    if not _project_access(project_id, workspace_id, user_id, db_path):
        return None
    rows = [
        dict(row)
        for row in _state(db_path)["experiments"].values()
        if row["project_id"] == project_id
        and row["workspace_id"] == workspace_id
        and row["owner_user_id"] == user_id
    ]
    return sorted(rows, key=lambda row: (row["updated_at"], row["experiment_id"]), reverse=True)


def create_experiment(
    project_id: str, workspace_id: str, user_id: str, title: str,
    *, protocol_id: str, protocol_version: str, status: str = "planned",
    content: str = "", db_path="unused",
) -> dict:
    title = (title or "").strip()
    protocol_id = (protocol_id or "").strip()
    protocol_version = (protocol_version or "").strip()
    if not title:
        raise ValueError("title is required")
    if not protocol_id or not protocol_version:
        raise ValueError("protocol_id and protocol_version are required")
    if status not in STATUSES:
        raise ValueError("invalid status")
    if not _project_access(project_id, workspace_id, user_id, db_path):
        raise PermissionError("project access denied")
    if not protocol_exists(protocol_id, db_path=db_path):
        raise ProtocolNotFound("protocol not found")
    state = _state(db_path)
    experiment_id = f"exp_{uuid.uuid4().hex}"
    now = _now().isoformat()
    row = {
        "experiment_id": experiment_id,
        "project_id": project_id,
        "workspace_id": workspace_id,
        "owner_user_id": user_id,
        "title": title,
        "status": status,
        "protocol_id": protocol_id,
        "protocol_version": protocol_version,
        "content": content,
        "data_class": "private",
        "current_revision": 1,
        "created_at": now,
        "updated_at": now,
    }
    state["experiments"][experiment_id] = row
    snapshot = _snapshot(row)
    state["revisions"].setdefault(experiment_id, []).append(
        {
            "revision_id": f"rev_{uuid.uuid4().hex}",
            "experiment_id": experiment_id,
            "workspace_id": workspace_id,
            "revision": 1,
            "content": json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
            "hash": _revision_hash(snapshot),
            "created_by": user_id,
            "created_at": now,
        }
    )
    _write_audit(state, experiment_id, workspace_id, user_id, "create", 1)
    return dict(row)


def get_experiment(experiment_id: str, workspace_id: str, user_id: str, *, db_path="unused"):
    state = _state(db_path)
    row = state["experiments"].get(experiment_id)
    if not row or row["workspace_id"] != workspace_id:
        return None
    if row["owner_user_id"] == user_id:
        return dict(row)
    if _active_approval(state, experiment_id, workspace_id, user_id):
        audit(workspace_id, user_id, "pi.read", target=experiment_id, db_path=db_path)
        return dict(row)
    return None


def update_experiment(
    experiment_id: str, workspace_id: str, user_id: str, *,
    title: str | None = None, status: str | None = None,
    content: str | None = None, db_path="unused",
):
    state = _state(db_path)
    row = state["experiments"].get(experiment_id)
    if not row or row["workspace_id"] != workspace_id or row["owner_user_id"] != user_id:
        return None
    fields = {}
    if title is not None:
        if not title.strip():
            raise ValueError("title is required")
        fields["title"] = title.strip()
    if status is not None:
        if status not in STATUSES:
            raise ValueError("invalid status")
        fields["status"] = status
    if content is not None:
        fields["content"] = content
    if fields:
        now = _now().isoformat()
        revision = int(row["current_revision"]) + 1
        snapshot = _snapshot(row)
        snapshot.update(fields)
        row.update(fields)
        row["current_revision"] = revision
        row["updated_at"] = now
        state["revisions"].setdefault(experiment_id, []).append(
            {
                "revision_id": f"rev_{uuid.uuid4().hex}",
                "experiment_id": experiment_id,
                "workspace_id": workspace_id,
                "revision": revision,
                "content": json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
                "hash": _revision_hash(snapshot),
                "created_by": user_id,
                "created_at": now,
            }
        )
        _write_audit(
            state, experiment_id, workspace_id, user_id, "update", revision,
            ",".join(sorted(fields)),
        )
    return get_experiment(experiment_id, workspace_id, user_id, db_path=db_path)


def list_revisions(experiment_id: str, workspace_id: str, user_id: str, *, db_path="unused"):
    if not get_experiment(experiment_id, workspace_id, user_id, db_path=db_path):
        return None
    rows = [
        {
            key: row[key]
            for key in ("revision_id", "revision", "hash", "created_by", "created_at", "content")
        }
        for row in _state(db_path)["revisions"].get(experiment_id, [])
    ]
    return sorted(rows, key=lambda row: row["revision"], reverse=True)


def get_audit(experiment_id: str, workspace_id: str, user_id: str, *, db_path="unused"):
    if not get_experiment(experiment_id, workspace_id, user_id, db_path=db_path):
        return None
    rows = [
        {
            key: row[key]
            for key in ("id", "actor_user_id", "action", "revision", "detail", "created_at")
        }
        for row in _state(db_path)["audit"].get(experiment_id, [])
    ]
    return sorted(rows, key=lambda row: row["id"])


def create_access_request(
    experiment_id: str, workspace_id: str, requester_user_id: str, *, db_path="unused"
):
    state = _state(db_path)
    if _workspace_role(workspace_id, requester_user_id, db_path) != "pi":
        return None
    experiment = state["experiments"].get(experiment_id)
    if not experiment or experiment["workspace_id"] != workspace_id:
        return None
    if experiment["owner_user_id"] == requester_user_id:
        return None
    if any(
        row["experiment_id"] == experiment_id
        and row["requester_user_id"] == requester_user_id
        and row["status"] in ("pending", "approved")
        for row in state["requests"].values()
    ):
        return None
    request_id = f"req_{uuid.uuid4().hex}"
    now = _now().isoformat()
    row = {
        "request_id": request_id,
        "experiment_id": experiment_id,
        "workspace_id": workspace_id,
        "requester_user_id": requester_user_id,
        "owner_user_id": experiment["owner_user_id"],
        "status": "pending",
        "scope": "read",
        "created_at": now,
        "decided_at": None,
        "expires_at": None,
    }
    state["requests"][request_id] = row
    audit(workspace_id, requester_user_id, "pi.request", target=experiment_id, db_path=db_path)
    return dict(row)


def list_access_requests(
    experiment_id: str, workspace_id: str, actor_user_id: str, *, db_path="unused"
):
    state = _state(db_path)
    experiment = state["experiments"].get(experiment_id)
    if not experiment or experiment["workspace_id"] != workspace_id:
        return None
    if experiment["owner_user_id"] == actor_user_id:
        rows = [
            row for row in state["requests"].values() if row["experiment_id"] == experiment_id
        ]
    elif _workspace_role(workspace_id, actor_user_id, db_path) == "pi":
        rows = [
            row
            for row in state["requests"].values()
            if row["experiment_id"] == experiment_id
            and row["requester_user_id"] == actor_user_id
        ]
    else:
        return []
    return sorted((dict(row) for row in rows), key=lambda row: row["created_at"], reverse=True)


def decide_access_request(
    experiment_id: str, request_id: str, workspace_id: str, owner_user_id: str,
    approve: bool, *, hours: int = 24, db_path="unused",
):
    state = _state(db_path)
    experiment = state["experiments"].get(experiment_id)
    if (
        not experiment
        or experiment["workspace_id"] != workspace_id
        or experiment["owner_user_id"] != owner_user_id
    ):
        return None
    row = state["requests"].get(request_id)
    if (
        not row
        or row["experiment_id"] != experiment_id
        or row["workspace_id"] != workspace_id
        or row["status"] != "pending"
    ):
        return None
    now = _now()
    row["status"] = "approved" if approve else "denied"
    row["decided_at"] = now.isoformat()
    row["expires_at"] = (
        (now + timedelta(hours=max(1, hours))).isoformat() if approve else None
    )
    audit(
        workspace_id,
        owner_user_id,
        "pi.approve" if approve else "pi.deny",
        target=experiment_id,
        detail=request_id,
        db_path=db_path,
    )
    return dict(row)


def sign_experiment(
    experiment_id: str, workspace_id: str, user_id: str, password: str,
    *, meaning: str = "author", db_path="unused",
):
    if meaning not in {"author", "reviewer", "approver"}:
        raise ValueError("invalid signature meaning")
    state = _state(db_path)
    experiment = state["experiments"].get(experiment_id)
    if (
        not experiment
        or experiment["workspace_id"] != workspace_id
        or experiment["owner_user_id"] != user_id
    ):
        return None
    if not verify_password(password, get_password_hash(user_id, db_path=db_path)):
        raise PermissionError("re-authentication failed")
    revision = int(experiment["current_revision"])
    rev = next(
        (
            row
            for row in state["revisions"].get(experiment_id, [])
            if row["revision"] == revision
        ),
        None,
    )
    if not rev:
        return None
    now = _now().isoformat()
    signature_id = f"sig_{uuid.uuid4().hex}"
    signature_hash = hashlib.sha256(
        f"{rev['hash']}|{user_id}|{meaning}|{now}".encode("utf-8")
    ).hexdigest()
    row = {
        "signature_id": signature_id,
        "experiment_id": experiment_id,
        "workspace_id": workspace_id,
        "revision": revision,
        "signer_user_id": user_id,
        "meaning": meaning,
        "record_hash": rev["hash"],
        "signature_hash": signature_hash,
        "created_at": now,
    }
    state["signatures"].setdefault(experiment_id, []).append(row)
    _write_audit(state, experiment_id, workspace_id, user_id, "sign", revision, meaning)
    return dict(row)


def list_signatures(experiment_id: str, workspace_id: str, user_id: str, *, db_path="unused"):
    if not get_experiment(experiment_id, workspace_id, user_id, db_path=db_path):
        return None
    rows = [
        {
            key: row[key]
            for key in (
                "signature_id", "revision", "signer_user_id", "meaning",
                "record_hash", "signature_hash", "created_at",
            )
        }
        for row in _state(db_path)["signatures"].get(experiment_id, [])
    ]
    return sorted(rows, key=lambda row: row["created_at"])


def list_workspace_requests(workspace_id: str, user_id: str, *, db_path="unused"):
    state = _state(db_path)
    role = _workspace_role(workspace_id, user_id, db_path)
    rows = []
    for row in state["requests"].values():
        if row["workspace_id"] != workspace_id:
            continue
        if role == "pi":
            if row["owner_user_id"] != user_id and row["requester_user_id"] != user_id:
                continue
        elif row["owner_user_id"] != user_id:
            continue
        experiment = state["experiments"].get(row["experiment_id"])
        rows.append({**row, "experiment_title": experiment["title"] if experiment else ""})
    return sorted(rows, key=lambda row: row["created_at"], reverse=True)
