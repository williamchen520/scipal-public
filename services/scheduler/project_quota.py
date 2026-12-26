"""E9 project-level quota, queue priority and admission audit."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

PRIORITY_MAP = {"high": 0, "normal": 5, "medium": 5, "low": 9}
PRIORITY_MIN = 0
PRIORITY_MAX = 9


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
