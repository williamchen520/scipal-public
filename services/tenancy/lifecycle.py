"""E8 tenant quota and lifecycle planning (non-destructive by default)."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.tenancy.capabilities import Principal, require_capability

TENANT_RE = re.compile(r"^[a-z][a-z0-9-]{2,40}$")
ACTIONS = {"delete", "migrate"}


class LifecycleError(ValueError):
    """Invalid tenant lifecycle or quota operation."""


def _tenant(value: str) -> str:
    tenant = str(value or "").strip().lower()
    if not TENANT_RE.fullmatch(tenant):
        raise LifecycleError("invalid tenant_id")
    return tenant


@dataclass(frozen=True)
class TenantQuota:
    tenant_id: str
    max_artifact_bytes: int = 0
    max_artifacts: int = 0
    max_concurrent_runs: int = 1
    updated_by: str = ""


class LifecycleStore(Protocol):
    def set_quota(self, quota: TenantQuota, *, actor: str) -> TenantQuota: ...
    def get_quota(self, tenant_id: str) -> TenantQuota | None: ...
    def create_plan(self, plan: dict[str, Any], *, actor: str) -> dict[str, Any]: ...
    def disable_stack(self, tenant_id: str, *, actor: str, reason: str) -> dict[str, Any] | None: ...


class PostgresLifecycleStore:
    def _audit(self, pg, tenant_id: str, action: str, actor: str, after: dict[str, Any]) -> None:
        append_audit(pg, new_event(
            workspace_id=tenant_id, aggregate_type="tenant_lifecycle",
            aggregate_id=tenant_id, action=f"tenant.{action}", result="succeeded",
            actor_id=actor, after=after,
        ))

    def set_quota(self, quota: TenantQuota, *, actor: str) -> TenantQuota:
        with core_connection() as pg:
            row = pg.execute(
                "INSERT INTO tenant_quotas "
                "(tenant_id,max_artifact_bytes,max_artifacts,max_concurrent_runs,updated_by,updated_at) "
                "VALUES (%s,%s,%s,%s,%s,now()) ON CONFLICT (tenant_id) DO UPDATE SET "
                "max_artifact_bytes=EXCLUDED.max_artifact_bytes, max_artifacts=EXCLUDED.max_artifacts, "
                "max_concurrent_runs=EXCLUDED.max_concurrent_runs, updated_by=EXCLUDED.updated_by, updated_at=now() "
                "RETURNING *",
                (quota.tenant_id, quota.max_artifact_bytes, quota.max_artifacts,
                 quota.max_concurrent_runs, actor),
            ).fetchone()
            self._audit(pg, quota.tenant_id, "quota.set", actor, {
                "max_artifact_bytes": quota.max_artifact_bytes,
                "max_artifacts": quota.max_artifacts,
                "max_concurrent_runs": quota.max_concurrent_runs,
            })
            pg.commit()
        return self._quota(row)

    def _quota(self, row) -> TenantQuota:
        data = dict(row)
        return TenantQuota(
            tenant_id=str(data["tenant_id"]),
            max_artifact_bytes=int(data.get("max_artifact_bytes") or 0),
            max_artifacts=int(data.get("max_artifacts") or 0),
            max_concurrent_runs=int(data.get("max_concurrent_runs") or 0),
            updated_by=str(data.get("updated_by") or ""),
        )

    def get_quota(self, tenant_id: str) -> TenantQuota | None:
        with core_connection() as pg:
            row = pg.execute("SELECT * FROM tenant_quotas WHERE tenant_id=%s", (tenant_id,)).fetchone()
        return self._quota(row) if row else None

    def create_plan(self, plan: dict[str, Any], *, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            row = pg.execute(
                "INSERT INTO tenant_lifecycle_plans "
                "(plan_id,tenant_id,action,target,status,reason,created_by) "
                "VALUES (%s,%s,%s,%s,'planned',%s,%s) "
                "ON CONFLICT (plan_id) DO NOTHING RETURNING *",
                (plan["plan_id"], plan["tenant_id"], plan["action"], plan["target"],
                 plan["reason"], actor),
            ).fetchone()
            if row is None:
                row = pg.execute(
                    "SELECT * FROM tenant_lifecycle_plans WHERE plan_id=%s", (plan["plan_id"],)
                ).fetchone()
            else:
                self._audit(pg, plan["tenant_id"], f"plan.{plan['action']}", actor, {
                    "plan_id": plan["plan_id"], "target": plan["target"], "status": "planned",
                })
            pg.commit()
        return dict(row)

    def disable_stack(self, tenant_id: str, *, actor: str, reason: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            row = pg.execute(
                "UPDATE tenant_stacks SET status='disabled', updated_at=now() "
                "WHERE tenant_id=%s RETURNING tenant_id,status", (tenant_id,),
            ).fetchone()
            if row:
                self._audit(pg, tenant_id, "disable", actor, {"status": "disabled", "reason": reason})
                pg.commit()
        return dict(row) if row else None


class TenantLifecycleService:
    def __init__(self, store: LifecycleStore | None = None) -> None:
        self.store = store or PostgresLifecycleStore()

    def set_quota(
        self,
        principal: Principal,
        tenant_id: str,
        *,
        max_artifact_bytes: int = 0,
        max_artifacts: int = 0,
        max_concurrent_runs: int = 1,
    ) -> TenantQuota:
        require_capability(principal, "platform.tenant.manage", "platform")
        tenant = _tenant(tenant_id)
        values = (max_artifact_bytes, max_artifacts, max_concurrent_runs)
        if any(int(value) < 0 for value in values):
            raise LifecycleError("quota values must be non-negative")
        quota = TenantQuota(
            tenant_id=tenant, max_artifact_bytes=int(max_artifact_bytes),
            max_artifacts=int(max_artifacts), max_concurrent_runs=int(max_concurrent_runs),
            updated_by=principal.user_id,
        )
        return self.store.set_quota(quota, actor=principal.user_id)

    def get_quota(self, principal: Principal, tenant_id: str) -> TenantQuota | None:
        require_capability(principal, "platform.tenant.manage", "platform")
        return self.store.get_quota(_tenant(tenant_id))

    def plan(
        self,
        principal: Principal,
        tenant_id: str,
        action: str,
        *,
        target: str = "",
        reason: str = "",
    ) -> dict[str, Any]:
        require_capability(principal, "platform.tenant.manage", "platform")
        tenant = _tenant(tenant_id)
        value = str(action or "").strip().lower()
        if value not in ACTIONS:
            raise LifecycleError("action must be delete or migrate")
        if value == "migrate" and not str(target or "").strip():
            raise LifecycleError("migration target is required")
        return self.store.create_plan({
            "plan_id": "lc_" + uuid.uuid4().hex[:16],
            "tenant_id": tenant,
            "action": value,
            "target": str(target or "").strip(),
            "reason": str(reason or "").strip(),
        }, actor=principal.user_id)

    def disable(self, principal: Principal, tenant_id: str, *, reason: str = "") -> dict[str, Any] | None:
        require_capability(principal, "platform.tenant.manage", "platform")
        tenant = _tenant(tenant_id)
        return self.store.disable_stack(tenant, actor=principal.user_id, reason=str(reason or ""))


def quota_allows(quota: TenantQuota, *, artifacts: int, bytes_used: int, concurrent_runs: int) -> bool:
    if quota.max_artifacts and artifacts > quota.max_artifacts:
        return False
    if quota.max_artifact_bytes and bytes_used > quota.max_artifact_bytes:
        return False
    if quota.max_concurrent_runs and concurrent_runs > quota.max_concurrent_runs:
        return False
    return True
