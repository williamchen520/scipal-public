"""E6 platform support access: break-glass, dual approval, expiry, audit."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.tenancy.capabilities import Principal, require_capability

TENANT_RE = re.compile(r"^[a-z][a-z0-9-]{2,40}$")
MAX_TTL_MINUTES = 60
DEFAULT_TTL_MINUTES = 30
SCOPES = {"read"}
STATUSES = {"requested", "approved", "active", "expired", "revoked", "denied"}


class SupportAccessError(ValueError):
    """Invalid support access operation."""


def _now(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _validate_tenant(value: str) -> str:
    tenant = str(value or "").strip().lower()
    if not TENANT_RE.fullmatch(tenant):
        raise SupportAccessError("invalid tenant_id")
    return tenant


@dataclass(frozen=True)
class SupportGrant:
    grant_id: str
    tenant_id: str
    requested_by: str
    reason: str
    scope: str
    status: str
    expires_at: datetime
    created_at: datetime | None = None
    activated_at: datetime | None = None
    revoked_at: datetime | None = None


class SupportStore(Protocol):
    def create(self, grant: SupportGrant, *, actor_id: str, now: datetime) -> SupportGrant: ...
    def get(self, grant_id: str) -> SupportGrant | None: ...
    def approvals(self, grant_id: str) -> list[dict[str, Any]]: ...
    def add_approval(self, grant_id: str, approver_id: str, decision: str, reason: str, *, now: datetime) -> None: ...
    def set_status(self, grant: SupportGrant, status: str, *, actor_id: str, now: datetime) -> SupportGrant: ...


class PostgresSupportStore:
    def _row(self, row) -> SupportGrant:
        data = dict(row)
        return SupportGrant(
            grant_id=str(data["grant_id"]),
            tenant_id=str(data["tenant_id"]),
            requested_by=str(data["requested_by"]),
            reason=str(data["reason"]),
            scope=str(data["scope"]),
            status=str(data["status"]),
            expires_at=data["expires_at"],
            created_at=data.get("created_at"),
            activated_at=data.get("activated_at"),
            revoked_at=data.get("revoked_at"),
        )

    def _audit(self, pg, grant: SupportGrant, action: str, actor_id: str, result: str = "succeeded") -> None:
        append_audit(pg, new_event(
            workspace_id=grant.tenant_id,
            aggregate_type="support_access",
            aggregate_id=grant.grant_id,
            action=f"support_access.{action}",
            result=result,
            actor_id=actor_id,
            after={"status": grant.status, "scope": grant.scope, "tenant_id": grant.tenant_id},
            reason=grant.reason,
            metadata={"requested_by": grant.requested_by, "expires_at": grant.expires_at.isoformat()},
        ))

    def create(self, grant: SupportGrant, *, actor_id: str, now: datetime) -> SupportGrant:
        with core_connection() as pg:
            row = pg.execute(
                "INSERT INTO tenant_support_access "
                "(grant_id,tenant_id,requested_by,reason,scope,status,created_at,expires_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
                (grant.grant_id, grant.tenant_id, grant.requested_by, grant.reason,
                 grant.scope, grant.status, now, grant.expires_at),
            ).fetchone()
            saved = self._row(row)
            self._audit(pg, saved, "requested", actor_id)
            pg.commit()
        return saved

    def get(self, grant_id: str) -> SupportGrant | None:
        with core_connection() as pg:
            row = pg.execute(
                "SELECT * FROM tenant_support_access WHERE grant_id=%s", (grant_id,)
            ).fetchone()
        return self._row(row) if row else None

    def approvals(self, grant_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            rows = pg.execute(
                "SELECT * FROM tenant_support_approvals WHERE grant_id=%s ORDER BY created_at",
                (grant_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_approval(self, grant_id: str, approver_id: str, decision: str, reason: str, *, now: datetime) -> None:
        with core_connection() as pg:
            pg.execute(
                "INSERT INTO tenant_support_approvals "
                "(grant_id,approver_id,decision,reason,created_at) VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT (grant_id,approver_id) DO UPDATE SET "
                "decision=EXCLUDED.decision, reason=EXCLUDED.reason, created_at=EXCLUDED.created_at",
                (grant_id, approver_id, decision, reason, now),
            )
            pg.commit()

    def set_status(self, grant: SupportGrant, status: str, *, actor_id: str, now: datetime) -> SupportGrant:
        with core_connection() as pg:
            row = pg.execute(
                "UPDATE tenant_support_access SET status=%s, updated_at=%s, "
                "activated_at=CASE WHEN %s='active' THEN %s ELSE activated_at END, "
                "revoked_at=CASE WHEN %s='revoked' THEN %s ELSE revoked_at END "
                "WHERE grant_id=%s RETURNING *",
                (status, now, status, now, status, now, grant.grant_id),
            ).fetchone()
            saved = self._row(row)
            self._audit(pg, saved, status, actor_id)
            pg.commit()
        return saved


class SupportAccessService:
    def __init__(self, store: SupportStore | None = None) -> None:
        self.store = store or PostgresSupportStore()

    def request(
        self,
        principal: Principal,
        tenant_id: str,
        reason: str,
        *,
        ttl_minutes: int = DEFAULT_TTL_MINUTES,
        scope: str = "read",
        now: datetime | None = None,
    ) -> SupportGrant:
        require_capability(principal, "platform.tenant.manage", "platform")
        tenant = _validate_tenant(tenant_id)
        text = str(reason or "").strip()
        if not text:
            raise SupportAccessError("support access reason is required")
        if scope not in SCOPES:
            raise SupportAccessError("support access scope must be read")
        if ttl_minutes < 1 or ttl_minutes > MAX_TTL_MINUTES:
            raise SupportAccessError(f"support access ttl must be 1-{MAX_TTL_MINUTES} minutes")
        current = _now(now)
        grant = SupportGrant(
            grant_id="sup_" + uuid.uuid4().hex[:16],
            tenant_id=tenant,
            requested_by=principal.user_id,
            reason=text,
            scope=scope,
            status="requested",
            expires_at=current + timedelta(minutes=ttl_minutes),
        )
        return self.store.create(grant, actor_id=principal.user_id, now=current)

    def decide(
        self,
        principal: Principal,
        grant_id: str,
        decision: str = "approve",
        *,
        reason: str = "",
        now: datetime | None = None,
    ) -> SupportGrant:
        require_capability(principal, "platform.tenant.manage", "platform")
        if decision not in {"approve", "deny"}:
            raise SupportAccessError("decision must be approve or deny")
        current = _now(now)
        grant = self.store.get(grant_id)
        if grant is None:
            raise SupportAccessError("support access grant not found")
        if grant.status in {"expired", "revoked", "denied", "active"}:
            raise SupportAccessError(f"support access is not pending: {grant.status}")
        if current >= grant.expires_at:
            self.store.set_status(grant, "expired", actor_id="system", now=current)
            raise SupportAccessError("support access grant expired")
        if grant.requested_by == principal.user_id:
            raise SupportAccessError("requester cannot approve support access")
        self.store.add_approval(grant_id, principal.user_id, decision, str(reason or ""), now=current)
        if decision == "deny":
            return self.store.set_status(grant, "denied", actor_id=principal.user_id, now=current)
        approvals = {row["approver_id"] for row in self.store.approvals(grant_id) if row["decision"] == "approve"}
        status = "active" if len(approvals) >= 2 else "approved"
        return self.store.set_status(grant, status, actor_id=principal.user_id, now=current)
