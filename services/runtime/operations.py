"""P0.22: durable runtime operation, attempt and receipt storage.

Operation is the idempotency unit. Task/attempt retries may reuse the same
Operation key; they must not create a second external side effect.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path

EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible"}
STATUSES = {
    "requested", "dispatched", "acknowledged", "committed", "failed",
    "cancelled", "unknown_outcome", "needs_reconcile", "compensated",
}
TRANSITIONS = {
    "requested": {"dispatched", "failed", "cancelled", "unknown_outcome"},
    "dispatched": {"acknowledged", "committed", "failed", "cancelled",
                   "unknown_outcome", "needs_reconcile"},
    "acknowledged": {"committed", "failed", "cancelled", "unknown_outcome", "needs_reconcile"},
    "unknown_outcome": {"committed", "failed", "cancelled", "needs_reconcile"},
    "needs_reconcile": {"committed", "failed", "cancelled", "unknown_outcome"},
    "failed": {"compensated"},
    "committed": {"compensated"},
    "cancelled": set(),
    "compensated": set(),
}


class OperationError(ValueError):
    def __init__(self, message: str, code: str = "operation_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "updated_at", "started_at", "finished_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    return value


def _required(value: Any, name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise OperationError(f"{name} is required", "invalid_operation")
    return text


def operation_request_hash(payload: dict[str, Any]) -> str:
    """Stable hash used to detect idempotency-key reuse with different input."""
    canonical = {
        "task_id": str(payload.get("task_id") or ""),
        "tool_release_id": str(payload.get("tool_release_id") or ""),
        "effect_class": str(payload.get("effect_class") or ""),
        "idempotency_key": str(payload.get("idempotency_key") or ""),
        "input_digest": str(payload.get("input_digest") or ""),
    }
    raw = json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_operation(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise OperationError("operation must be an object", "invalid_operation")
    task_id = _required(payload.get("task_id"), "task_id")
    effect_class = _required(payload.get("effect_class"), "effect_class")
    idempotency_key = _required(payload.get("idempotency_key"), "idempotency_key")
    if effect_class not in EFFECT_CLASSES:
        raise OperationError(f"invalid effect_class: {effect_class!r}", "invalid_effect_class")
    if len(idempotency_key) > 512:
        raise OperationError("idempotency_key is too long", "invalid_idempotency_key")
    return {
        "task_id": task_id,
        "attempt_id": str(payload.get("attempt_id") or ""),
        "tool_release_id": str(payload.get("tool_release_id") or ""),
        "effect_class": effect_class,
        "idempotency_key": idempotency_key,
        "request_hash": str(payload.get("request_hash") or operation_request_hash(payload)),
    }


def require_transition(current: str, target: str) -> None:
    if current not in STATUSES or target not in STATUSES:
        raise OperationError(f"invalid operation status: {current!r} -> {target!r}", "invalid_status")
    if current == target:
        return
    if target not in TRANSITIONS.get(current, set()):
        raise OperationError(f"invalid operation transition: {current} -> {target}", "invalid_transition")


def receipt_hash(receipt: dict[str, Any]) -> str:
    raw = json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


class OperationRegistry:
    def get(self, workspace_id: str, operation_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM runtime_operations WHERE workspace_id=%s AND operation_id=%s",
                (workspace_id, operation_id),
            ).fetchone()
        return _row(row)

    def get_by_key(self, workspace_id: str, idempotency_key: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM runtime_operations WHERE workspace_id=%s AND idempotency_key=%s",
                (workspace_id, idempotency_key),
            ).fetchone()
        return _row(row)

    def list(
        self,
        workspace_id: str,
        *,
        status: str = "",
        task_id: str = "",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = ["workspace_id=%s"]
        params: list[Any] = [workspace_id]
        if status:
            if status not in STATUSES:
                raise OperationError(f"invalid status: {status!r}", "invalid_status")
            clauses.append("status=%s")
            params.append(status)
        if task_id:
            clauses.append("task_id=%s")
            params.append(task_id)
        bounded = max(1, min(int(limit), 500))
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM runtime_operations WHERE " + " AND ".join(clauses)
                + " ORDER BY created_at DESC, operation_id LIMIT %s",
                (*params, bounded),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_attempts(
        self, workspace_id: str, operation_id: str, *, limit: int = 200,
    ) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), 500))
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM runtime_operation_attempts "
                "WHERE workspace_id=%s AND operation_id=%s ORDER BY attempt LIMIT %s",
                (workspace_id, operation_id, bounded),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_receipts(
        self, workspace_id: str, operation_id: str, *, limit: int = 100,
    ) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), 500))
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM runtime_receipts "
                "WHERE workspace_id=%s AND operation_id=%s ORDER BY created_at DESC LIMIT %s",
                (workspace_id, operation_id, bounded),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def get_detail(self, workspace_id: str, operation_id: str) -> dict[str, Any] | None:
        operation = self.get(workspace_id, operation_id)
        if operation is None:
            return None
        return {
            "operation": operation,
            "attempts": self.list_attempts(workspace_id, operation_id),
            "receipts": self.list_receipts(workspace_id, operation_id),
        }

    def retry(self, workspace_id: str, operation_id: str) -> dict[str, Any] | None:
        """Allow an explicit retry only for a failed operation.

        unknown_outcome and cancelled are intentionally excluded: they require
        reconciliation or a new decision, not a blind retry.
        """
        current = self.get(workspace_id, operation_id)
        if current is None:
            raise OperationError("operation not found", "operation_not_found")
        status = str(current.get("status") or "")
        if status == "requested":
            return current
        if status != "failed":
            raise OperationError(
                f"operation in status {status!r} cannot be retried",
                "retry_not_allowed",
            )
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE runtime_operations SET status='requested', "
                "external_operation_id='', receipt_json='{}'::jsonb, "
                "retry_count=retry_count+1, updated_at=now() "
                "WHERE workspace_id=%s AND operation_id=%s RETURNING *",
                (workspace_id, operation_id),
            ).fetchone()
            pg.commit()
        return _row(row)

    def cancel(self, workspace_id: str, operation_id: str) -> dict[str, Any] | None:
        """Cancel only a reserved requested operation.

        Dispatched/committed/unknown outcomes are not silently relabeled as
        cancelled; external cancellation and reconciliation are separate.
        """
        current = self.get(workspace_id, operation_id)
        if current is None:
            raise OperationError("operation not found", "operation_not_found")
        status = str(current.get("status") or "")
        if status == "cancelled":
            return current
        if status != "requested":
            raise OperationError(
                f"operation in status {status!r} cannot be cancelled",
                "cancel_not_possible",
            )
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE runtime_operations SET status='cancelled', updated_at=now() "
                "WHERE workspace_id=%s AND operation_id=%s RETURNING *",
                (workspace_id, operation_id),
            ).fetchone()
            pg.commit()
        return _row(row)

    def create_or_get(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Return the existing Operation for a key, or reserve a new one."""
        if not workspace_id:
            raise OperationError("workspace_id is required", "invalid_workspace")
        value = validate_operation(payload)
        operation_id = str(payload.get("operation_id") or ("op_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                """
                INSERT INTO runtime_operations
                  (workspace_id,operation_id,task_id,attempt_id,tool_release_id,
                   effect_class,idempotency_key,request_hash,status,created_by)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'requested',%s)
                ON CONFLICT (workspace_id, idempotency_key) DO NOTHING
                RETURNING *
                """,
                (workspace_id, operation_id, value["task_id"], value["attempt_id"],
                 value["tool_release_id"], value["effect_class"], value["idempotency_key"],
                 value["request_hash"], actor or ""),
            ).fetchone()
            created = row is not None
            if row is None:
                row = pg.execute(
                    "SELECT * FROM runtime_operations WHERE workspace_id=%s AND idempotency_key=%s",
                    (workspace_id, value["idempotency_key"]),
                ).fetchone()
                if row is None:
                    raise OperationError("operation reservation disappeared", "operation_not_found")
                if str(row["request_hash"] or "") != value["request_hash"]:
                    raise OperationError(
                        "idempotency_key reused with different request",
                        "idempotency_conflict",
                    )
            pg.commit()
        return {"operation": _row(row) or {}, "created": created}

    def record_attempt(
        self,
        workspace_id: str,
        operation_id: str,
        attempt: int,
        *,
        status: str = "dispatched",
        error_class: str = "",
        error_message: str = "",
    ) -> dict[str, Any]:
        if status not in STATUSES:
            raise OperationError(f"invalid attempt status: {status!r}", "invalid_status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                """
                INSERT INTO runtime_operation_attempts
                  (workspace_id,operation_id,attempt,status,error_class,error_message,finished_at)
                VALUES (%s,%s,%s,%s,%s,%s,
                        CASE WHEN %s IN ('committed','failed','cancelled','compensated')
                             THEN now() ELSE NULL END)
                ON CONFLICT (workspace_id, operation_id, attempt)
                DO UPDATE SET status=EXCLUDED.status,
                              error_class=EXCLUDED.error_class,
                              error_message=EXCLUDED.error_message,
                              finished_at=EXCLUDED.finished_at
                RETURNING *
                """,
                (workspace_id, operation_id, attempt, status, error_class, error_message, status),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def record_receipt(
        self,
        workspace_id: str,
        operation_id: str,
        receipt: dict[str, Any],
        *,
        receipt_id: str = "",
        external_operation_id: str = "",
    ) -> dict[str, Any]:
        if not isinstance(receipt, dict):
            raise OperationError("receipt must be an object", "invalid_receipt")
        receipt_id = receipt_id or ("rcpt_" + uuid.uuid4().hex[:16])
        digest = receipt_hash(receipt)
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                """
                INSERT INTO runtime_receipts
                  (workspace_id,receipt_id,operation_id,receipt_json,receipt_hash,external_operation_id)
                VALUES (%s,%s,%s,%s::jsonb,%s,%s)
                ON CONFLICT (workspace_id, receipt_id) DO NOTHING
                RETURNING *
                """,
                (workspace_id, receipt_id, operation_id, json.dumps(receipt, ensure_ascii=False),
                 digest, external_operation_id),
            ).fetchone()
            if row is None:
                row = pg.execute(
                    "SELECT * FROM runtime_receipts WHERE workspace_id=%s AND receipt_id=%s",
                    (workspace_id, receipt_id),
                ).fetchone()
            pg.commit()
        return _row(row) or {}

    def mark(
        self,
        workspace_id: str,
        operation_id: str,
        status: str,
        *,
        receipt: dict[str, Any] | None = None,
        external_operation_id: str = "",
    ) -> dict[str, Any] | None:
        current = self.get(workspace_id, operation_id)
        if current is None:
            raise OperationError("operation not found", "operation_not_found")
        require_transition(str(current.get("status") or ""), status)
        receipt_payload = receipt if isinstance(receipt, dict) else None
        attempt = int(current.get("retry_count") or 0) + 1
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                """
                UPDATE runtime_operations
                SET status=%s, updated_at=now(),
                    external_operation_id=CASE WHEN %s <> '' THEN %s ELSE external_operation_id END,
                    receipt_json=CASE WHEN %s::jsonb <> '{}'::jsonb THEN %s::jsonb ELSE receipt_json END
                WHERE workspace_id=%s AND operation_id=%s
                RETURNING *
                """,
                (status, external_operation_id, external_operation_id,
                 json.dumps(receipt_payload or {}, ensure_ascii=False),
                 json.dumps(receipt_payload or {}, ensure_ascii=False),
                 workspace_id, operation_id),
            ).fetchone()
            error_class = status if status in {"failed", "unknown_outcome", "needs_reconcile"} else ""
            pg.execute(
                """
                INSERT INTO runtime_operation_attempts
                  (workspace_id,operation_id,attempt,status,error_class,error_message,finished_at)
                VALUES (%s,%s,%s,%s,%s,%s,
                        CASE WHEN %s IN ('committed','failed','cancelled','compensated')
                             THEN now() ELSE NULL END)
                ON CONFLICT (workspace_id, operation_id, attempt)
                DO UPDATE SET status=EXCLUDED.status,
                              error_class=EXCLUDED.error_class,
                              error_message=EXCLUDED.error_message,
                              finished_at=EXCLUDED.finished_at
                """,
                (workspace_id, operation_id, attempt, status, error_class, "", status),
            )
            if receipt_payload:
                digest = receipt_hash(receipt_payload)
                receipt_id = "rcpt_" + hashlib.sha256(
                    f"{workspace_id}:{operation_id}:{digest}".encode("utf-8")
                ).hexdigest()[:32]
                pg.execute(
                    """
                    INSERT INTO runtime_receipts
                      (workspace_id,receipt_id,operation_id,receipt_json,receipt_hash,external_operation_id)
                    VALUES (%s,%s,%s,%s::jsonb,%s,%s)
                    ON CONFLICT (workspace_id, receipt_id) DO NOTHING
                    """,
                    (
                        workspace_id, receipt_id, operation_id,
                        json.dumps(receipt_payload, ensure_ascii=False),
                        digest, external_operation_id,
                    ),
                )
            pg.commit()
        return _row(row)
