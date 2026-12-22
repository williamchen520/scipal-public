"""TTL-bound derived Context Snapshot store for TS Agent re-handoff."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.runtime.bio_context import ContextPackError, validate_context_pack
from services.runtime.canonical_json import sha256_hex
from services.runtime.ts_agent_context import validate_context_anchor

DEFAULT_TTL_DAYS = 7
TTL_DAYS = {
    "public": 30,
    "metadata_only": 30,
    "schema_only": 7,
    "approved_data": 1,
    "restricted": 1,
    "mixed": 1,
}


class SnapshotError(ValueError):
    def __init__(self, message: str, code: str = "snapshot_error") -> None:
        super().__init__(message)
        self.code = code


def snapshot_ttl_days(data_class: str) -> int:
    value = str(data_class or "").strip().lower()
    if value == "raw":
        raise SnapshotError("raw data cannot be snapshotted", "raw_not_allowed")
    return TTL_DAYS.get(value, DEFAULT_TTL_DAYS)


def _utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def build_snapshot(
    pack: dict[str, Any],
    anchor: dict[str, Any],
    *,
    now: datetime | None = None,
    data_class: str = "",
    ttl_days: int | None = None,
) -> dict[str, Any]:
    errors = validate_context_pack(pack)
    if errors:
        raise ContextPackError("; ".join(errors))
    errors = validate_context_anchor(anchor)
    if errors:
        raise ContextPackError("; ".join(errors))
    if str(anchor.get("context_digest") or "") != str(pack.get("context_digest") or ""):
        raise SnapshotError("anchor and pack context_digest mismatch", "digest_mismatch")
    data_class = str(data_class or pack.get("data_class") or "")
    days = max(1, int(ttl_days)) if ttl_days is not None else snapshot_ttl_days(data_class)
    created = _utc(now)
    expires = created + timedelta(days=days)
    snapshot_id = "ctxsnap_" + sha256_hex({
        "workspace_id": pack.get("workspace_id"),
        "context_id": pack.get("context_id"),
        "context_digest": pack.get("context_digest"),
    })[:24]
    return {
        "snapshot_id": snapshot_id,
        "workspace_id": str(pack.get("workspace_id") or ""),
        "case_id": str(pack.get("case_id") or ""),
        "task_id": str(pack.get("task_id") or ""),
        "run_id": str(pack.get("run_id") or ""),
        "context_id": str(pack.get("context_id") or ""),
        "context_digest": str(pack.get("context_digest") or ""),
        "stage": str(pack.get("stage") or ""),
        "policy_version": str(pack.get("policy_version") or ""),
        "data_class": data_class,
        "snapshot_json": pack,
        "anchor_json": anchor,
        "ttl_days": days,
        "created_at": created.isoformat(),
        "expires_at": expires.isoformat(),
    }


def save_snapshot(
    pack: dict[str, Any],
    anchor: dict[str, Any],
    *,
    now: datetime | None = None,
    data_class: str = "",
    ttl_days: int | None = None,
    actor: str = "",
) -> dict[str, Any]:
    snapshot = build_snapshot(
        pack, anchor, now=now, data_class=data_class, ttl_days=ttl_days,
    )
    with core_connection() as pg:
        row = pg.execute(
            "INSERT INTO ts_agent_context_snapshots "
            "(snapshot_id,workspace_id,case_id,task_id,run_id,context_id,context_digest,"
            "stage,policy_version,data_class,snapshot_json,anchor_json,created_by,created_at,expires_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s) "
            "ON CONFLICT (snapshot_id) DO NOTHING RETURNING *",
            (
                snapshot["snapshot_id"], snapshot["workspace_id"], snapshot["case_id"],
                snapshot["task_id"], snapshot["run_id"], snapshot["context_id"],
                snapshot["context_digest"], snapshot["stage"], snapshot["policy_version"],
                snapshot["data_class"], json.dumps(snapshot["snapshot_json"], ensure_ascii=False),
                json.dumps(snapshot["anchor_json"], ensure_ascii=False), actor,
                snapshot["created_at"], snapshot["expires_at"],
            ),
        ).fetchone()
        if row is None:
            row = pg.execute(
                "SELECT * FROM ts_agent_context_snapshots WHERE snapshot_id=%s",
                (snapshot["snapshot_id"],),
            ).fetchone()
        pg.commit()
    return dict(row) if row else snapshot


def get_snapshot(
    snapshot_id: str, *, now: datetime | None = None,
) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute(
            "SELECT * FROM ts_agent_context_snapshots "
            "WHERE snapshot_id=%s AND expires_at > %s",
            (snapshot_id, _utc(now)),
        ).fetchone()
    if row is None:
        return None
    result = dict(row)
    for field in ("snapshot_json", "anchor_json"):
        value = result.get(field)
        if isinstance(value, str):
            result[field] = json.loads(value)
    return result


def purge_expired(*, now: datetime | None = None) -> int:
    with core_connection() as pg:
        cursor = pg.execute(
            "DELETE FROM ts_agent_context_snapshots WHERE expires_at <= %s",
            (_utc(now),),
        )
        pg.commit()
    return int(getattr(cursor, "rowcount", 0) or 0)
