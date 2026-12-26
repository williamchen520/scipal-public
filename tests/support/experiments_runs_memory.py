"""In-memory experiment run store for tests."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from config.settings import DATABASE_PATH
from services.experiments import pg_runs
from services.experiments.service import get_experiment


RUN_STATUSES = ("planned", "running", "completed", "failed", "abandoned")

_RUNS: dict[str, dict[str, dict]] = {}


def _db_key(db_path) -> str:
    return str(Path(db_path))


def _store(db_path) -> dict[str, dict]:
    return _RUNS.setdefault(_db_key(db_path), {})


def list_runs(
    experiment_id: str,
    workspace_id: str,
    user_id: str,
    *,
    db_path: str | Path = DATABASE_PATH,
) -> list[dict] | None:
    if pg_runs.enabled():
        return pg_runs.list_runs(experiment_id, workspace_id, user_id)
    if not get_experiment(experiment_id, workspace_id, user_id, db_path=db_path):
        return None
    rows = [
        dict(row)
        for row in _store(db_path).values()
        if row["experiment_id"] == experiment_id
        and row["workspace_id"] == workspace_id
        and row["owner_user_id"] == user_id
    ]
    return sorted(rows, key=lambda row: (row["created_at"], row["run_id"]))


def create_run(
    experiment_id: str,
    workspace_id: str,
    user_id: str,
    title: str,
    *,
    status: str = "planned",
    planned: dict | None = None,
    actual: dict | None = None,
    observations: str = "",
    result: str = "",
    db_path: str | Path = DATABASE_PATH,
) -> dict:
    title = (title or "").strip()
    if not title:
        raise ValueError("title is required")
    if status not in RUN_STATUSES:
        raise ValueError("invalid status")
    if pg_runs.enabled():
        return pg_runs.create_run(
            experiment_id,
            workspace_id,
            user_id,
            title,
            status=status,
            planned=planned,
            actual=actual,
            observations=observations,
            result=result,
        )
    experiment = get_experiment(experiment_id, workspace_id, user_id, db_path=db_path)
    if not experiment or experiment["owner_user_id"] != user_id:
        raise PermissionError("experiment access denied")
    run_id = f"run_{uuid.uuid4().hex}"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    row = {
        "run_id": run_id,
        "experiment_id": experiment_id,
        "workspace_id": workspace_id,
        "owner_user_id": user_id,
        "protocol_id": experiment["protocol_id"],
        "title": title,
        "operator": None,
        "run_date": None,
        "status": status,
        "planned_json": json.dumps(planned or {}, ensure_ascii=False),
        "actual_json": json.dumps(actual or {}, ensure_ascii=False),
        "observations": observations,
        "result": result,
        "notes": "",
        "started_at": None,
        "ended_at": None,
        "created_at": now,
        "updated_at": now,
    }
    _store(db_path)[run_id] = row
    return dict(row)


def get_run(
    run_id: str,
    workspace_id: str,
    user_id: str,
    *,
    db_path: str | Path = DATABASE_PATH,
) -> dict | None:
    if pg_runs.enabled():
        return pg_runs.get_run(run_id, workspace_id, user_id)
    row = _store(db_path).get(run_id)
    if row is None:
        return None
    if row["workspace_id"] != workspace_id or row["owner_user_id"] != user_id:
        return None
    return dict(row)


def update_run(
    run_id: str,
    workspace_id: str,
    user_id: str,
    *,
    title: str | None = None,
    status: str | None = None,
    planned: dict | None = None,
    actual: dict | None = None,
    observations: str | None = None,
    result: str | None = None,
    db_path: str | Path = DATABASE_PATH,
) -> dict | None:
    if pg_runs.enabled():
        return pg_runs.update_run(
            run_id,
            workspace_id,
            user_id,
            title=title,
            status=status,
            planned=planned,
            actual=actual,
            observations=observations,
            result=result,
        )
    row = get_run(run_id, workspace_id, user_id, db_path=db_path)
    if row is None:
        return None
    if title is not None:
        if not title.strip():
            raise ValueError("title is required")
        row["title"] = title.strip()
    if status is not None:
        if status not in RUN_STATUSES:
            raise ValueError("invalid status")
        row["status"] = status
    if planned is not None:
        row["planned_json"] = json.dumps(planned, ensure_ascii=False)
    if actual is not None:
        row["actual_json"] = json.dumps(actual, ensure_ascii=False)
    if observations is not None:
        row["observations"] = observations
    if result is not None:
        row["result"] = result
    row["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _store(db_path)[run_id] = row
    return dict(row)
