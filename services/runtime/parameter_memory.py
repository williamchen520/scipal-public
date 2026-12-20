"""Parameter-level memory for reusable tool outcomes (open-source report P2)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Iterable, Protocol

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event
from services.runtime.code_parameters import canonical_digest

OUTCOMES = {"success", "failure", "unknown"}


class ParameterMemoryError(ValueError):
    def __init__(self, message: str, code: str = "parameter_memory_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(row: Any) -> dict[str, Any]:
    value = dict(row)
    for timestamp in ("expires_at", "created_at", "updated_at"):
        if value.get(timestamp) is not None and hasattr(value[timestamp], "isoformat"):
            value[timestamp] = value[timestamp].isoformat()
    for source, target in (
        ("value_json", "value"), ("evidence_refs_json", "evidence_refs"),
        ("conditions_json", "conditions"),
    ):
        if source in value:
            value[target] = value.pop(source)
    return value


class ParameterMemoryStore(Protocol):
    def save(self, record: dict[str, Any]) -> dict[str, Any]: ...
    def query(self, workspace_id: str, **filters: Any) -> list[dict[str, Any]]: ...
    def invalidate(
        self, workspace_id: str, memory_id: str, reason: str, actor: str = "system",
    ) -> dict[str, Any]: ...
    def expire(
        self, workspace_id: str, memory_id: str, reason: str, actor: str = "system",
    ) -> dict[str, Any]: ...
    def expire_due(
        self, now: str, actor: str, limit: int = 100,
    ) -> list[dict[str, Any]]: ...


class PostgresParameterMemoryStore:
    def save(self, record: dict[str, Any]) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO parameter_memories "
                "(workspace_id,memory_id,tool_id,tool_version,parameter_name,value_json,"
                "dataset_id,evidence_refs_json,outcome,conditions_json,status,reason,"
                "expires_at,created_by,created_at,updated_at) "
                "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (workspace_id,memory_id) DO NOTHING RETURNING *",
                (
                    record["workspace_id"], record["memory_id"], record["tool_id"],
                    record["tool_version"], record["parameter_name"],
                    json.dumps(record["value"], ensure_ascii=False),
                    record["dataset_id"],
                    json.dumps(record["evidence_refs"], ensure_ascii=False),
                    record["outcome"],
                    json.dumps(record["conditions"], ensure_ascii=False),
                    record["status"], record.get("reason") or "", record.get("expires_at"),
                    record["created_by"], record["created_at"], record["updated_at"],
                ),
            ).fetchone()
            if row is not None:
                append_audit(pg, new_event(
                    workspace_id=record["workspace_id"],
                    aggregate_type="parameter_memory",
                    aggregate_id=record["memory_id"],
                    action="code.parameter_memory.recorded",
                    result="succeeded",
                    actor_id=record["created_by"],
                    object_digest=canonical_digest({
                        "value": record["value"],
                        "conditions": record["conditions"],
                        "evidence_refs": record["evidence_refs"],
                    }),
                    metadata={
                        "tool_id": record["tool_id"],
                        "tool_version": record["tool_version"],
                        "parameter_name": record["parameter_name"],
                        "dataset_id": record["dataset_id"],
                        "outcome": record["outcome"],
                    },
                ))
            else:
                existing = pg.execute(
                    "SELECT * FROM parameter_memories WHERE workspace_id=%s AND memory_id=%s",
                    (record["workspace_id"], record["memory_id"]),
                ).fetchone()
                if existing is None:
                    raise ParameterMemoryError("parameter memory persistence failed")
                row = existing
            pg.commit()
        return _row(row)

    def query(
        self,
        workspace_id: str,
        *,
        tool_id: str = "",
        parameter_name: str = "",
        dataset_id: str = "",
        outcome: str = "",
        include_invalid: bool = False,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = ["workspace_id=%s"]
        params: list[Any] = [workspace_id]
        if tool_id:
            clauses.append("tool_id=%s")
            params.append(tool_id)
        if parameter_name:
            clauses.append("parameter_name=%s")
            params.append(parameter_name)
        if dataset_id:
            clauses.append("dataset_id=%s")
            params.append(dataset_id)
        if outcome:
            clauses.append("outcome=%s")
            params.append(outcome)
        if not include_invalid:
            clauses.append("status='active'")
            clauses.append("(expires_at IS NULL OR expires_at > now())")
        params.append(max(1, min(int(limit), 200)))
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM parameter_memories WHERE " + " AND ".join(clauses) +
                " ORDER BY created_at DESC LIMIT %s",
                tuple(params),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def invalidate(
        self, workspace_id: str, memory_id: str, reason: str, actor: str = "system",
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE parameter_memories SET status='invalidated', reason=%s, updated_at=now() "
                "WHERE workspace_id=%s AND memory_id=%s AND status='active' RETURNING *",
                (reason, workspace_id, memory_id),
            ).fetchone()
            if row is None:
                raise ParameterMemoryError("active parameter memory not found", "memory_not_found")
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="parameter_memory",
                aggregate_id=memory_id,
                action="code.parameter_memory.invalidated",
                result="succeeded",
                actor_id=actor,
                metadata={"reason": reason},
            ))
            pg.commit()
        return _row(row)

    def expire(
        self, workspace_id: str, memory_id: str, reason: str, actor: str = "system",
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE parameter_memories SET status='expired', reason=%s, updated_at=now() "
                "WHERE workspace_id=%s AND memory_id=%s AND status='active' RETURNING *",
                (reason, workspace_id, memory_id),
            ).fetchone()
            if row is None:
                existing = pg.execute(
                    "SELECT * FROM parameter_memories WHERE workspace_id=%s AND memory_id=%s",
                    (workspace_id, memory_id),
                ).fetchone()
                if existing is None:
                    raise ParameterMemoryError(
                        "active parameter memory not found", "memory_not_found",
                    )
                if str(existing["status"]) == "expired":
                    return _row(existing)
                raise ParameterMemoryError(
                    "parameter memory is not active", "memory_not_active",
                )
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="parameter_memory",
                aggregate_id=memory_id,
                action="code.parameter_memory.expired",
                result="succeeded",
                actor_id=actor,
                metadata={"reason": reason},
            ))
            pg.commit()
        return _row(row)

    def expire_due(
        self, now: str, actor: str, limit: int = 100,
    ) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT workspace_id, memory_id FROM parameter_memories "
                "WHERE status='active' AND expires_at IS NOT NULL "
                "AND expires_at <= %s::timestamptz "
                "ORDER BY expires_at LIMIT %s",
                (now, limit),
            ).fetchall()
        expired: list[dict[str, Any]] = []
        for row in rows:
            try:
                expired.append(self.expire(
                    str(row["workspace_id"]), str(row["memory_id"]),
                    "expired by sweeper", actor,
                ))
            except ParameterMemoryError as exc:
                if exc.code != "memory_not_active":
                    raise
        return expired


class ParameterMemoryRegistry:
    def __init__(self, store: ParameterMemoryStore | None = None) -> None:
        self.store = store or PostgresParameterMemoryStore()

    def record(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not str(workspace_id or "").strip() or not str(actor or "").strip():
            raise ParameterMemoryError("workspace_id and actor are required", "invalid_request")
        if not str(payload.get("tool_id") or "").strip():
            raise ParameterMemoryError("tool_id is required", "invalid_request")
        if not str(payload.get("parameter_name") or "").strip():
            raise ParameterMemoryError("parameter_name is required", "invalid_request")
        if "value" not in payload:
            raise ParameterMemoryError("value is required", "invalid_request")
        outcome = str(payload.get("outcome") or "unknown")
        if outcome not in OUTCOMES:
            raise ParameterMemoryError("invalid outcome", "invalid_outcome")
        evidence_refs = payload.get("evidence_refs") or []
        conditions = payload.get("conditions") or {}
        if not isinstance(evidence_refs, list):
            raise ParameterMemoryError("evidence_refs must be a list", "invalid_request")
        if not isinstance(conditions, dict):
            raise ParameterMemoryError("conditions must be an object", "invalid_request")
        now = _now()
        record = {
            "workspace_id": workspace_id,
            "memory_id": str(payload.get("memory_id") or ("mem_" + uuid.uuid4().hex[:16])),
            "tool_id": str(payload.get("tool_id") or "").strip(),
            "tool_version": str(payload.get("tool_version") or "").strip(),
            "parameter_name": str(payload.get("parameter_name") or "").strip(),
            "value": payload.get("value"),
            "dataset_id": str(payload.get("dataset_id") or "").strip(),
            "evidence_refs": evidence_refs,
            "outcome": outcome,
            "conditions": conditions,
            "status": "active",
            "reason": "",
            "expires_at": payload.get("expires_at"),
            "created_by": str(actor),
            "created_at": now,
            "updated_at": now,
        }
        return self.store.save(record)

    def query(self, workspace_id: str, **filters: Any) -> list[dict[str, Any]]:
        return self.store.query(workspace_id, **filters)

    def invalidate(
        self, workspace_id: str, memory_id: str, reason: str = "", actor: str = "system",
    ) -> dict[str, Any]:
        return self.store.invalidate(workspace_id, memory_id, reason, actor)

    def expire(
        self, workspace_id: str, memory_id: str, reason: str = "", actor: str = "system",
    ) -> dict[str, Any]:
        return self.store.expire(workspace_id, memory_id, reason, actor)

    def sweep_expired(
        self, now: datetime | None = None, *, actor: str = "memory-sweeper",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if limit < 1:
            raise ParameterMemoryError("limit must be positive", "invalid_request")
        timestamp = now.isoformat() if now is not None else _now()
        return self.store.expire_due(timestamp, actor, limit)


def parameter_memory_hints(
    workspace_id: str,
    tool_id: str,
    dataset_id: str,
    parameter_names: Iterable[str],
    *,
    registry: ParameterMemoryRegistry | None = None,
    limit: int = 50,
    outcome: str = "",
    sort_by: str = "created_at",
    order: str = "desc",
) -> list[dict[str, Any]]:
    if outcome and outcome not in OUTCOMES:
        raise ParameterMemoryError("invalid outcome", "invalid_outcome")
    if sort_by not in {"created_at", "outcome"}:
        raise ParameterMemoryError("invalid sort field", "invalid_sort")
    if order not in {"asc", "desc"}:
        raise ParameterMemoryError("invalid sort order", "invalid_sort")
    names = {str(name) for name in parameter_names if str(name)}
    if not names:
        return []
    rows = (registry or ParameterMemoryRegistry()).query(
        workspace_id, tool_id=tool_id, dataset_id=dataset_id,
        outcome=outcome, limit=limit,
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        name = str(row.get("parameter_name") or "")
        if name not in names:
            continue
        grouped.setdefault(name, []).append({
            "memory_id": row.get("memory_id"),
            "value": row.get("value"),
            "outcome": row.get("outcome"),
            "dataset_id": row.get("dataset_id"),
            "evidence_refs": row.get("evidence_refs") or [],
            "conditions": row.get("conditions") or {},
            "created_at": row.get("created_at"),
        })
    for memories in grouped.values():
        memories.sort(
            key=lambda item: str(item.get(sort_by) or ""),
            reverse=order == "desc",
        )
    return [
        {"parameter_name": name, "memories": grouped[name]}
        for name in sorted(grouped)
    ]
