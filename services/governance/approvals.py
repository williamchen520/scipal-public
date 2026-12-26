"""Object-bound human approvals for high-risk actions (Audit Chain v2)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event
from services.governance.personal_approval import actor_is_human, is_self_approvable

APPROVAL_STATES = {"active", "used", "expired", "revoked"}
APPROVAL_TRUST_ROOT_ENV = "SCIPAL_APPROVAL_TRUST_ROOT_KEY"
APPROVAL_TRUST_ROOT_KEY_FILE_ENV = "SCIPAL_APPROVAL_TRUST_ROOT_KEY_FILE"
APPROVAL_TRUST_ROOT_PREVIOUS_ENV = "SCIPAL_APPROVAL_TRUST_ROOT_PREVIOUS_KEYS"


class ApprovalError(ValueError):
    def __init__(self, message: str, code: str = "approval_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value or "")


def _trust_root_key() -> str:
    key = os.environ.get(APPROVAL_TRUST_ROOT_ENV, "").strip()
    if key:
        return key
    path = os.environ.get(APPROVAL_TRUST_ROOT_KEY_FILE_ENV, "").strip()
    if not path:
        return ""
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _trust_root_verification_keys() -> list[str]:
    keys = []
    current = _trust_root_key()
    if current:
        keys.append(current)
    previous = os.environ.get(APPROVAL_TRUST_ROOT_PREVIOUS_ENV, "")
    keys.extend(
        key.strip()
        for key in previous.split(",")
        if key.strip()
    )
    return keys


def _approval_signing_payload(record: "ApprovalRecord") -> str:
    return json.dumps({
        "approval_id": record.approval_id,
        "workspace_id": record.workspace_id,
        "actor_id": record.actor_id,
        "action": record.action,
        "target_type": record.target_type,
        "target_id": record.target_id,
        "target_digest": record.target_digest,
        "scope": record.scope,
        "expires_at": record.expires_at,
        "nonce": record.nonce,
        "single_use": record.single_use,
        "created_at": record.created_at,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sign_approval(record: "ApprovalRecord", key: str) -> str:
    digest = hmac.new(
        key.encode("utf-8"),
        _approval_signing_payload(record).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return "hmac-sha256:" + digest


def _signature_valid(record: "ApprovalRecord", key: str) -> bool:
    expected = _sign_approval(record, key)
    return bool(record.signature) and hmac.compare_digest(record.signature, expected)


def approval_signature_status(record: "ApprovalRecord") -> str:
    if not record.signature:
        return "unsigned"
    keys = _trust_root_verification_keys()
    if not keys:
        return "unverified"
    return "valid" if any(_signature_valid(record, key) for key in keys) else "invalid"


def approval_effective_state(record: "ApprovalRecord", now: datetime | None = None) -> str:
    if record.state != "active":
        return record.state
    if not record.expires_at:
        return "active"
    try:
        expires = datetime.fromisoformat(record.expires_at)
    except ValueError:
        return "active"
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    return "expired" if expires <= (now or _now()) else "active"


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: str
    workspace_id: str
    actor_id: str
    action: str
    target_type: str
    target_id: str
    target_digest: str
    scope: str = ""
    expires_at: str = ""
    nonce: str = ""
    single_use: bool = True
    used_at: str = ""
    state: str = "active"
    revocation_reason: str = ""
    created_at: str = ""
    audit_event_id: str = ""
    signature: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "approval_id": self.approval_id,
            "workspace_id": self.workspace_id,
            "actor_id": self.actor_id,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "target_digest": self.target_digest,
            "scope": self.scope,
            "expires_at": self.expires_at,
            "nonce": self.nonce,
            "single_use": self.single_use,
            "used_at": self.used_at,
            "state": self.state,
            "revocation_reason": self.revocation_reason,
            "created_at": self.created_at,
            "audit_event_id": self.audit_event_id,
            "signature": self.signature,
        }

    @classmethod
    def from_row(cls, row: Any) -> "ApprovalRecord":
        value = dict(row)
        return cls(
            approval_id=str(value["approval_id"]),
            workspace_id=str(value["workspace_id"]),
            actor_id=str(value["actor_id"]),
            action=str(value["action"]),
            target_type=str(value["target_type"]),
            target_id=str(value["target_id"]),
            target_digest=str(value["target_digest"]),
            scope=str(value.get("scope") or ""),
            expires_at=_iso(value.get("expires_at")),
            nonce=str(value.get("nonce") or ""),
            single_use=bool(value.get("single_use", True)),
            used_at=_iso(value.get("used_at")) if value.get("used_at") else "",
            state=str(value.get("state") or "active"),
            revocation_reason=str(value.get("revocation_reason") or ""),
            created_at=_iso(value.get("created_at")),
            audit_event_id=str(value.get("audit_event_id") or ""),
            signature=str(value.get("signature") or ""),
        )

    def validate_use(
        self,
        *,
        workspace_id: str,
        action: str,
        target_type: str,
        target_id: str,
        target_digest: str,
        scope: str = "",
        actor_id: str = "",
        nonce: str = "",
        require_actor: bool = False,
        require_nonce: bool = False,
    ) -> None:
        if self.workspace_id != workspace_id:
            raise ApprovalError("approval workspace mismatch", "approval_workspace_mismatch")
        if self.state != "active":
            if self.state == "expired":
                raise ApprovalError("approval expired", "approval_expired")
            raise ApprovalError("approval is not active", "approval_not_active")
        if self.used_at and self.single_use:
            raise ApprovalError("approval already used", "approval_already_used")
        if self.expires_at and datetime.fromisoformat(self.expires_at) <= _now():
            raise ApprovalError("approval expired", "approval_expired")
        if require_actor and self.actor_id != actor_id:
            raise ApprovalError("approval actor mismatch", "approval_actor_mismatch")
        if require_nonce and not nonce:
            raise ApprovalError("approval nonce required", "approval_nonce_required")
        if nonce and self.nonce and not hmac.compare_digest(self.nonce, nonce):
            raise ApprovalError("approval nonce mismatch", "approval_nonce_mismatch")
        if self.action != action:
            raise ApprovalError("approval action mismatch", "approval_action_mismatch")
        if self.scope and self.scope != scope:
            raise ApprovalError("approval scope mismatch", "approval_scope_mismatch")
        if (
            self.target_type != target_type
            or self.target_id != target_id
            or self.target_digest != target_digest
        ):
            raise ApprovalError("approval target mismatch", "approval_target_mismatch")


class ApprovalStore(Protocol):
    def save(self, record: ApprovalRecord) -> ApprovalRecord: ...
    def get(self, approval_id: str) -> ApprovalRecord | None: ...
    def mark_used(
        self, approval_id: str, used_at: str, actor: str,
    ) -> ApprovalRecord: ...
    def revoke(
        self, approval_id: str, actor: str, reason: str,
    ) -> ApprovalRecord: ...
    def mark_expired(self, approval_id: str, actor: str) -> ApprovalRecord: ...
    def expire_due(
        self, now: str, actor: str, limit: int = 100,
    ) -> list[ApprovalRecord]: ...
    def record_denied(self, approval_id: str, actor: str, reason: str) -> None: ...


class PostgresApprovalStore:
    def save(self, record: ApprovalRecord) -> ApprovalRecord:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO human_approvals "
                "(approval_id,workspace_id,actor_id,action,target_type,target_id,target_digest,"
                "scope,expires_at,nonce,single_use,state,created_at,signature) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (approval_id) DO NOTHING RETURNING *",
                (
                    record.approval_id, record.workspace_id, record.actor_id,
                    record.action, record.target_type, record.target_id, record.target_digest,
                    record.scope, record.expires_at, record.nonce,
                    record.single_use, record.state, record.created_at,
                    record.signature,
                ),
            ).fetchone()
            if row is not None:
                event = new_event(
                    workspace_id=record.workspace_id,
                    aggregate_type="human_approval",
                    aggregate_id=record.approval_id,
                    action="human.approval.issued",
                    result="succeeded",
                    actor_id=record.actor_id,
                    actor_type="human",
                    auth_method="approval",
                    object_digest=record.target_digest,
                    approval_id=record.approval_id,
                    approval_scope=record.scope,
                    approval_expires=record.expires_at,
                    metadata={
                        "action": record.action,
                        "target_type": record.target_type,
                        "target_id": record.target_id,
                        "single_use": record.single_use,
                        "personal_self_approval": is_self_approvable(record.action),
                    },
                )
                append_audit(pg, event)
                pg.execute(
                    "UPDATE human_approvals SET audit_event_id=%s WHERE approval_id=%s",
                    (event.event_id, record.approval_id),
                )
            else:
                existing = pg.execute(
                    "SELECT * FROM human_approvals WHERE approval_id=%s",
                    (record.approval_id,),
                ).fetchone()
                if existing is None:
                    raise ApprovalError("approval persistence failed", "approval_persistence_failed")
                row = existing
            pg.commit()
        return ApprovalRecord.from_row(row)

    def get(self, approval_id: str) -> ApprovalRecord | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM human_approvals WHERE approval_id=%s",
                (approval_id,),
            ).fetchone()
        return ApprovalRecord.from_row(row) if row else None

    def mark_used(
        self, approval_id: str, used_at: str, actor: str,
    ) -> ApprovalRecord:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM human_approvals WHERE approval_id=%s FOR UPDATE",
                (approval_id,),
            ).fetchone()
            if row is None:
                raise ApprovalError("approval not found", "approval_not_found")
            record = ApprovalRecord.from_row(row)
            if record.state != "active":
                raise ApprovalError("approval is not active", "approval_not_active")
            if record.used_at and record.single_use:
                raise ApprovalError("approval already used", "approval_already_used")
            new_state = "used" if record.single_use else "active"
            updated = pg.execute(
                "UPDATE human_approvals SET state=%s, used_at=%s "
                "WHERE approval_id=%s RETURNING *",
                (new_state, used_at, approval_id),
            ).fetchone()
            event = new_event(
                workspace_id=record.workspace_id,
                aggregate_type="human_approval",
                aggregate_id=record.approval_id,
                action="human.approval.used",
                result="succeeded",
                actor_id=actor,
                actor_type="human" if actor_is_human(actor) else "worker",
                auth_method="approval",
                object_digest=record.target_digest,
                approval_id=record.approval_id,
                approval_scope=record.scope,
                approval_expires=record.expires_at,
                metadata={
                    "action": record.action,
                    "target_type": record.target_type,
                    "target_id": record.target_id,
                    "personal_self_approval": is_self_approvable(record.action),
                },
            )
            append_audit(pg, event)
            pg.commit()
        return ApprovalRecord.from_row(updated)

    def revoke(
        self, approval_id: str, actor: str, reason: str,
    ) -> ApprovalRecord:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM human_approvals WHERE approval_id=%s FOR UPDATE",
                (approval_id,),
            ).fetchone()
            if row is None:
                raise ApprovalError("approval not found", "approval_not_found")
            record = ApprovalRecord.from_row(row)
            if record.state == "revoked":
                return record
            if record.state != "active":
                raise ApprovalError("approval is not active", "approval_not_active")
            updated = pg.execute(
                "UPDATE human_approvals SET state='revoked', revocation_reason=%s "
                "WHERE approval_id=%s RETURNING *",
                (reason, approval_id),
            ).fetchone()
            event = new_event(
                workspace_id=record.workspace_id,
                aggregate_type="human_approval",
                aggregate_id=record.approval_id,
                action="human.approval.revoked",
                result="succeeded",
                actor_id=actor,
                actor_type="human" if actor_is_human(actor) else "worker",
                auth_method="approval",
                object_digest=record.target_digest,
                approval_id=record.approval_id,
                approval_scope=record.scope,
                approval_expires=record.expires_at,
                metadata={
                    "action": record.action,
                    "target_type": record.target_type,
                    "target_id": record.target_id,
                    "reason": reason,
                    "personal_self_approval": is_self_approvable(record.action),
                },
            )
            append_audit(pg, event)
            pg.commit()
        return ApprovalRecord.from_row(updated)

    def mark_expired(self, approval_id: str, actor: str) -> ApprovalRecord:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM human_approvals WHERE approval_id=%s FOR UPDATE",
                (approval_id,),
            ).fetchone()
            if row is None:
                raise ApprovalError("approval not found", "approval_not_found")
            record = ApprovalRecord.from_row(row)
            if record.state == "expired":
                return record
            if record.state != "active":
                raise ApprovalError("approval is not active", "approval_not_active")
            updated = pg.execute(
                "UPDATE human_approvals SET state='expired' "
                "WHERE approval_id=%s RETURNING *",
                (approval_id,),
            ).fetchone()
            event = new_event(
                workspace_id=record.workspace_id,
                aggregate_type="human_approval",
                aggregate_id=record.approval_id,
                action="human.approval.expired",
                result="succeeded",
                actor_id=actor,
                actor_type="human" if actor_is_human(actor) else "worker",
                auth_method="approval",
                object_digest=record.target_digest,
                approval_id=record.approval_id,
                approval_scope=record.scope,
                approval_expires=record.expires_at,
                metadata={
                    "action": record.action,
                    "target_type": record.target_type,
                    "target_id": record.target_id,
                    "expires_at": record.expires_at,
                    "personal_self_approval": is_self_approvable(record.action),
                },
            )
            append_audit(pg, event)
            pg.commit()
        return ApprovalRecord.from_row(updated)

    def record_denied(self, approval_id: str, actor: str, reason: str) -> None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM human_approvals WHERE approval_id=%s",
                (approval_id,),
            ).fetchone()
            if row is None:
                return
            record = ApprovalRecord.from_row(row)
            append_audit(pg, new_event(
                workspace_id=record.workspace_id,
                aggregate_type="human_approval",
                aggregate_id=record.approval_id,
                action="human.approval.denied",
                result="denied",
                actor_id=actor,
                actor_type="human" if actor_is_human(actor) else "worker",
                auth_method="approval",
                object_digest=record.target_digest,
                approval_id=record.approval_id,
                approval_scope=record.scope,
                approval_expires=record.expires_at,
                metadata={
                    "action": record.action,
                    "target_type": record.target_type,
                    "target_id": record.target_id,
                    "reason": reason,
                    "personal_self_approval": is_self_approvable(record.action),
                },
            ))
            pg.commit()

    def expire_due(
        self, now: str, actor: str, limit: int = 100,
    ) -> list[ApprovalRecord]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT approval_id FROM human_approvals "
                "WHERE state='active' AND expires_at IS NOT NULL "
                "AND expires_at <= %s::timestamptz "
                "ORDER BY expires_at LIMIT %s",
                (now, limit),
            ).fetchall()
        expired: list[ApprovalRecord] = []
        for row in rows:
            try:
                expired.append(self.mark_expired(str(row["approval_id"]), actor))
            except ApprovalError as exc:
                if exc.code != "approval_not_active":
                    raise
        return expired


class ApprovalRegistry:
    def __init__(self, store: ApprovalStore | None = None) -> None:
        self.store = store or PostgresApprovalStore()

    def create(
        self,
        workspace_id: str,
        actor: str,
        action: str,
        *,
        target_type: str,
        target_id: str,
        target_digest: str,
        scope: str = "",
        ttl_seconds: int = 86400,
        single_use: bool = True,
    ) -> ApprovalRecord:
        if not actor_is_human(actor):
            raise ApprovalError("only a human can issue approval", "approval_human_required")
        if not str(workspace_id or "").strip():
            raise ApprovalError("workspace_id is required", "invalid_request")
        if not action or not target_type or not target_id or not target_digest:
            raise ApprovalError("approval target is required", "invalid_request")
        if ttl_seconds < 1:
            raise ApprovalError("ttl_seconds must be positive", "invalid_request")
        created = _now()
        record = ApprovalRecord(
            approval_id="appr_" + uuid.uuid4().hex[:16],
            workspace_id=workspace_id,
            actor_id=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_digest=target_digest,
            scope=scope,
            expires_at=(created + timedelta(seconds=ttl_seconds)).isoformat(),
            nonce=secrets.token_hex(16),
            single_use=bool(single_use),
            created_at=created.isoformat(),
        )
        if _trust_root_key():
            record = replace(record, signature=_sign_approval(record, _trust_root_key()))
        return self.store.save(record)

    def get(self, approval_id: str) -> ApprovalRecord | None:
        return self.store.get(approval_id)

    def use(
        self,
        approval_id: str,
        *,
        workspace_id: str,
        action: str,
        target_type: str,
        target_id: str,
        target_digest: str,
        scope: str = "",
        actor: str = "system",
        actor_id: str = "",
        nonce: str = "",
        require_actor: bool = False,
        require_nonce: bool = False,
    ) -> ApprovalRecord:
        record = self.store.get(approval_id)
        if record is None:
            raise ApprovalError("approval not found", "approval_not_found")
        try:
            self._verify_trust_root(record)
            if approval_effective_state(record) == "expired":
                self.store.mark_expired(approval_id, actor)
                raise ApprovalError("approval expired", "approval_expired")
            record.validate_use(
                workspace_id=workspace_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                target_digest=target_digest,
                scope=scope,
                actor_id=actor_id,
                nonce=nonce,
                require_actor=require_actor,
                require_nonce=require_nonce,
            )
        except ApprovalError as exc:
            if exc.code != "approval_expired":
                self._record_denied(approval_id, actor, exc.code)
            raise
        return self.store.mark_used(
            approval_id, _now().isoformat(), actor,
        )

    def revoke(
        self, approval_id: str, actor: str, reason: str = "",
        *, workspace_id: str = "",
    ) -> ApprovalRecord:
        if not actor_is_human(actor):
            raise ApprovalError("only a human can revoke approval", "approval_human_required")
        record = self.store.get(approval_id)
        if record is None:
            raise ApprovalError("approval not found", "approval_not_found")
        if workspace_id and record.workspace_id != workspace_id:
            raise ApprovalError("approval workspace mismatch", "approval_workspace_mismatch")
        self._verify_trust_root(record)
        if approval_effective_state(record) == "expired":
            self.store.mark_expired(approval_id, actor)
            raise ApprovalError("approval expired", "approval_expired")
        return self.store.revoke(approval_id, actor, str(reason or ""))

    def sweep_expired(
        self, now: datetime | None = None, *, actor: str = "approval-sweeper",
        limit: int = 100,
    ) -> list[ApprovalRecord]:
        if limit < 1:
            raise ApprovalError("limit must be positive", "invalid_request")
        return self.store.expire_due((now or _now()).isoformat(), actor, limit)

    def _verify_trust_root(self, record: ApprovalRecord) -> None:
        keys = _trust_root_verification_keys()
        if not keys:
            return
        if not any(_signature_valid(record, key) for key in keys):
            raise ApprovalError("approval signature invalid", "approval_signature_invalid")

    def _record_denied(self, approval_id: str, actor: str, reason: str) -> None:
        try:
            self.store.record_denied(approval_id, actor, reason)
        except Exception:  # noqa: BLE001 - denial audit must not hide the denial
            pass
