"""E9 project-level quota, queue priority and admission audit."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event

PRIORITY_MAP = {"high": 0, "normal": 5, "medium": 5, "low": 9}
PRIORITY_MIN = 0
PRIORITY_MAX = 9
PROJECT_QUOTA_CLAIM_LOCK_KEY = "project_quota_claim"


class ProjectQuotaError(ValueError):
    def __init__(self, message: str, code: str = "project_quota_error") -> None:
        super().__init__(message)
        self.code = code


def parse_priority(value: Any, default: int = 5) -> int:
    if value is None or value == "":
        return int(default)
    if isinstance(value, str) and value.strip().lower() in PRIORITY_MAP:
        return PRIORITY_MAP[value.strip().lower()]
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ProjectQuotaError("priority must be 0..9 or high/normal/low") from exc
    if not PRIORITY_MIN <= parsed <= PRIORITY_MAX:
        raise ProjectQuotaError("priority must be 0..9")
    return parsed


@dataclass(frozen=True)
class ProjectQuota:
    project_id: str
    max_queued: int = 0
    max_running: int = 0
    priority: int = 5
    task_type_limits: dict[str, int] = field(default_factory=dict)
    updated_by: str = ""

    def __post_init__(self) -> None:
        if not str(self.project_id or "").strip():
            raise ProjectQuotaError("project_id is required", "invalid_project")
        if int(self.max_queued) < 0 or int(self.max_running) < 0:
            raise ProjectQuotaError("quota values must be non-negative")
        if not PRIORITY_MIN <= int(self.priority) <= PRIORITY_MAX:
            raise ProjectQuotaError("priority must be 0..9")
        for value in (self.task_type_limits or {}).values():
            if int(value) < 0:
                raise ProjectQuotaError("task type quota must be non-negative")

    def as_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "max_queued": self.max_queued,
            "max_running": self.max_running,
            "priority": self.priority,
            "task_type_limits": dict(self.task_type_limits),
            "updated_by": self.updated_by,
        }


@dataclass(frozen=True)
class ProjectAdmissionDecision:
    project_id: str
    action: str
    reason: str
    priority: int
    task_id: str = ""

    @property
    def allowed(self) -> bool:
        return self.action == "admit"

    @property
    def queued(self) -> bool:
        return self.action == "queue"

    def as_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "task_id": self.task_id,
            "action": self.action,
            "allowed": self.allowed,
            "queued": self.queued,
            "reason": self.reason,
            "priority": self.priority,
        }


def admit(
    quota: ProjectQuota,
    *,
    queued: int,
    running: int,
    task_type: str = "",
    running_by_type: dict[str, int] | None = None,
    priority: Any = None,
    task_id: str = "",
) -> ProjectAdmissionDecision:
    effective_priority = parse_priority(priority, quota.priority)
    if quota.max_queued and int(queued) >= quota.max_queued:
        return ProjectAdmissionDecision(
            project_id=quota.project_id, action="reject", task_id=task_id,
            reason="project_queue_quota_exceeded", priority=effective_priority,
        )
    if quota.max_running and int(running) >= quota.max_running:
        return ProjectAdmissionDecision(
            project_id=quota.project_id, action="queue", task_id=task_id,
            reason="project_running_quota_exceeded", priority=effective_priority,
        )
    limit = int((quota.task_type_limits or {}).get(task_type, 0))
    if limit and task_type and int((running_by_type or {}).get(task_type, 0)) >= limit:
        return ProjectAdmissionDecision(
            project_id=quota.project_id, action="queue", task_id=task_id,
            reason="task_type_running_quota_exceeded", priority=effective_priority,
        )
    return ProjectAdmissionDecision(
        project_id=quota.project_id, action="admit", task_id=task_id,
        reason="allowed", priority=effective_priority,
    )


def order_queue(
    items: Iterable[dict[str, Any]],
    quotas: dict[str, ProjectQuota] | None = None,
) -> list[dict[str, Any]]:
    """Order queued tasks by effective priority, then arrival time and task id."""
    known = quotas or {}
    rows = [dict(item) for item in items]

    def key(item: dict[str, Any]) -> tuple[int, float, str]:
        project_id = str(item.get("project_id") or "")
        quota = known.get(project_id)
        default_priority = quota.priority if quota else 5
        return (
            parse_priority(item.get("priority"), default_priority),
            float(item.get("created_at") or 0),
            str(item.get("task_id") or ""),
        )

    return sorted(rows, key=key)


def select_next(
    items: Iterable[dict[str, Any]],
    quotas: dict[str, ProjectQuota] | None = None,
) -> dict[str, Any] | None:
    ordered = order_queue(items, quotas)
    return ordered[0] if ordered else None


class ProjectQuotaRegistry:
    """Small policy registry with an optional audit sink.

    The registry is intentionally storage-agnostic; callers can pass a
    callback that writes the returned event to the existing governance audit.
    """

    def __init__(self, audit_sink: Callable[[dict[str, Any]], None] | None = None) -> None:
        self._quotas: dict[str, ProjectQuota] = {}
        self._audit_sink = audit_sink
        self.events: list[dict[str, Any]] = []

    def _audit(self, event: dict[str, Any]) -> None:
        self.events.append(event)
        if self._audit_sink is not None:
            self._audit_sink(event)

    def set_quota(self, quota: ProjectQuota, *, actor: str = "") -> ProjectQuota:
        value = ProjectQuota(
            project_id=quota.project_id,
            max_queued=quota.max_queued,
            max_running=quota.max_running,
            priority=quota.priority,
            task_type_limits=dict(quota.task_type_limits),
            updated_by=str(actor or quota.updated_by or ""),
        )
        self._quotas[value.project_id] = value
        self._audit({
            "action": "project.quota.set",
            "actor": value.updated_by,
            "project_id": value.project_id,
            "after": value.as_dict(),
        })
        return value

    def get_quota(self, project_id: str) -> ProjectQuota | None:
        return self._quotas.get(str(project_id or ""))

    def decide(
        self,
        project_id: str,
        *,
        queued: int,
        running: int,
        task_type: str = "",
        running_by_type: dict[str, int] | None = None,
        priority: Any = None,
        task_id: str = "",
        actor: str = "",
    ) -> ProjectAdmissionDecision:
        quota = self.get_quota(project_id) or ProjectQuota(project_id)
        decision = admit(
            quota,
            queued=queued,
            running=running,
            task_type=task_type,
            running_by_type=running_by_type,
            priority=priority,
            task_id=task_id,
        )
        self._audit({
            "action": "project.admission",
            "actor": str(actor or ""),
            "project_id": decision.project_id,
            "decision": decision.as_dict(),
        })
        return decision

    def order_queue(self, items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        return order_queue(items, self._quotas)


class PostgresProjectQuotaStore:
    """Persistent project quota configuration, admission counts and audit."""

    @staticmethod
    def _quota(row) -> ProjectQuota:
        data = dict(row)
        limits = data.get("task_type_limits") or {}
        if isinstance(limits, str):
            limits = json.loads(limits)
        return ProjectQuota(
            project_id=str(data.get("project_id") or ""),
            max_queued=int(data.get("max_queued") or 0),
            max_running=int(data.get("max_running") or 0),
            priority=5 if data.get("priority") is None else int(data["priority"]),
            task_type_limits={str(k): int(v) for k, v in (limits or {}).items()},
            updated_by=str(data.get("updated_by") or ""),
        )

    def set_quota(self, quota: ProjectQuota, *, actor: str = "") -> ProjectQuota:
        value = ProjectQuota(
            project_id=quota.project_id,
            max_queued=quota.max_queued,
            max_running=quota.max_running,
            priority=quota.priority,
            task_type_limits=dict(quota.task_type_limits),
            updated_by=str(actor or quota.updated_by or ""),
        )
        with core_connection() as pg:
            self._lock(pg, value.project_id)
            self._claim_lock(pg)
            row = pg.execute(
                "INSERT INTO project_quotas "
                "(project_id,max_queued,max_running,priority,task_type_limits,updated_by,updated_at) "
                "VALUES (%s,%s,%s,%s,%s::jsonb,%s,now()) "
                "ON CONFLICT (project_id) DO UPDATE SET "
                "max_queued=EXCLUDED.max_queued, max_running=EXCLUDED.max_running, "
                "priority=EXCLUDED.priority, task_type_limits=EXCLUDED.task_type_limits, "
                "updated_by=EXCLUDED.updated_by, updated_at=now() RETURNING *",
                (
                    value.project_id, value.max_queued, value.max_running,
                    value.priority, json.dumps(value.task_type_limits), value.updated_by,
                ),
            ).fetchone()
            append_audit(pg, new_event(
                workspace_id=value.project_id,
                aggregate_type="project_quota",
                aggregate_id=value.project_id,
                action="project.quota.set",
                result="succeeded",
                actor_id=value.updated_by,
                after=value.as_dict(),
            ))
            pg.commit()
        return self._quota(row) if row else value

    def get_quota(self, project_id: str) -> ProjectQuota | None:
        with core_connection() as pg:
            return self._get_quota(pg, project_id)

    def list_quotas(self) -> list[ProjectQuota]:
        with core_connection() as pg:
            rows = pg.execute(
                "SELECT * FROM project_quotas ORDER BY project_id",
            ).fetchall()
        return [self._quota(row) for row in rows]

    def delete_quota(self, project_id: str, *, actor: str = "") -> bool:
        with core_connection() as pg:
            self._lock(pg, project_id)
            self._claim_lock(pg)
            row = pg.execute(
                "DELETE FROM project_quotas WHERE project_id=%s RETURNING *",
                (str(project_id or ""),),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=str(project_id or ""),
                    aggregate_type="project_quota",
                    aggregate_id=str(project_id or ""),
                    action="project.quota.delete",
                    result="succeeded",
                    actor_id=str(actor or ""),
                    before=self._quota(row).as_dict(),
                ))
            pg.commit()
        return row is not None

    def counts(self, project_id: str) -> dict[str, Any]:
        with core_connection() as pg:
            return self._counts(pg, project_id)

    @staticmethod
    def _lock(pg, project_id: str) -> None:
        pg.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)",
            (f"project_quota:{project_id}",),
        )

    @staticmethod
    def _claim_lock(pg) -> None:
        pg.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)",
            (PROJECT_QUOTA_CLAIM_LOCK_KEY,),
        )

    def _get_quota(self, pg, project_id: str) -> ProjectQuota | None:
        row = pg.execute(
            "SELECT * FROM project_quotas WHERE project_id=%s", (str(project_id or ""),),
        ).fetchone()
        return self._quota(row) if row else None

    @staticmethod
    def _counts(pg, project_id: str) -> dict[str, Any]:
        rows = pg.execute(
            "SELECT status,type,count(*) AS count FROM agent_tasks "
            "WHERE input_json->>'project_id'=%s AND status IN ('queued','running') "
            "GROUP BY status,type",
            (str(project_id or ""),),
        ).fetchall()
        queued = 0
        running = 0
        by_type: dict[str, int] = {}
        for row in rows:
            value = dict(row)
            status = str(value.get("status") or "")
            task_type = str(value.get("type") or "")
            amount = int(value.get("count") or 0)
            if status == "queued":
                queued += amount
            elif status == "running":
                running += amount
                if task_type:
                    by_type[task_type] = by_type.get(task_type, 0) + amount
        return {"queued": queued, "running": running, "running_by_type": by_type}

    def admission_in_transaction(
        self,
        pg,
        project_id: str,
        *,
        task_type: str = "",
        priority: Any = None,
        task_id: str = "",
        actor: str = "",
    ) -> ProjectAdmissionDecision:
        """Lock, count, decide and audit on the caller's transaction."""
        self._lock(pg, project_id)
        quota = self._get_quota(pg, project_id) or ProjectQuota(project_id)
        counts = self._counts(pg, project_id)
        decision = admit(
            quota,
            queued=int(counts.get("queued") or 0),
            running=int(counts.get("running") or 0),
            task_type=task_type,
            running_by_type=dict(counts.get("running_by_type") or {}),
            priority=priority,
            task_id=task_id,
        )
        self._record_admission(pg, decision, actor=actor)
        return decision

    @staticmethod
    def _record_admission(
        pg,
        decision: ProjectAdmissionDecision,
        *,
        actor: str = "",
    ) -> None:
        append_audit(pg, new_event(
            workspace_id=decision.project_id,
            aggregate_type="project_quota",
            aggregate_id=decision.project_id,
            action="project.admission",
            result=decision.action,
            actor_id=str(actor or ""),
            reason=decision.reason,
            metadata=decision.as_dict(),
        ))

    def record_admission(self, decision: ProjectAdmissionDecision, *, actor: str = "") -> None:
        with core_connection() as pg:
            self._record_admission(pg, decision, actor=actor)
            pg.commit()


class ProjectQuotaService:
    """Persistent admission service used by task creation and release tooling."""

    def __init__(self, store: PostgresProjectQuotaStore | None = None) -> None:
        self.store = store or PostgresProjectQuotaStore()

    def set_quota(self, quota: ProjectQuota, *, actor: str = "") -> ProjectQuota:
        return self.store.set_quota(quota, actor=actor)

    def get_quota(self, project_id: str) -> ProjectQuota | None:
        return self.store.get_quota(project_id)

    def list_quotas(self) -> list[ProjectQuota]:
        return self.store.list_quotas()

    def delete_quota(self, project_id: str, *, actor: str = "") -> bool:
        return self.store.delete_quota(project_id, actor=actor)

    def snapshot(self, project_id: str) -> dict[str, Any]:
        """Return effective quota/configuration together with current usage."""
        configured = self.get_quota(project_id)
        quota = configured or ProjectQuota(project_id)
        usage = self.store.counts(project_id)
        return {
            "available": True,
            "configured": configured is not None,
            "quota": quota.as_dict(),
            "usage": {
                "queued": int(usage.get("queued") or 0),
                "running": int(usage.get("running") or 0),
                "running_by_type": dict(usage.get("running_by_type") or {}),
            },
        }

    def admission(
        self,
        project_id: str,
        *,
        task_type: str = "",
        priority: Any = None,
        task_id: str = "",
        actor: str = "",
    ) -> ProjectAdmissionDecision:
        if hasattr(self.store, "admission_in_transaction"):
            with core_connection() as pg:
                decision = self.store.admission_in_transaction(
                    pg,
                    project_id,
                    task_type=task_type,
                    priority=priority,
                    task_id=task_id,
                    actor=actor,
                )
                pg.commit()
                return decision
        quota = self.store.get_quota(project_id) or ProjectQuota(project_id)
        counts = self.store.counts(project_id)
        decision = admit(
            quota,
            queued=int(counts.get("queued") or 0),
            running=int(counts.get("running") or 0),
            task_type=task_type,
            running_by_type=dict(counts.get("running_by_type") or {}),
            priority=priority,
            task_id=task_id,
        )
        self.store.record_admission(decision, actor=actor)
        return decision

    def admission_in_transaction(
        self,
        pg,
        project_id: str,
        *,
        task_type: str = "",
        priority: Any = None,
        task_id: str = "",
        actor: str = "",
    ) -> ProjectAdmissionDecision:
        return self.store.admission_in_transaction(
            pg,
            project_id,
            task_type=task_type,
            priority=priority,
            task_id=task_id,
            actor=actor,
        )
