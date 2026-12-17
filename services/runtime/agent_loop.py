"""P0.12: Agent bounded inner loop + Orchestrator decision protocol.

The inner loop only runs one Agent. Cross-agent delegation is explicit and
must pass through the Orchestrator decision, so there is no hidden mesh.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.agents.contracts import AgentResult

TASK_STATES = {
    "pending", "running", "awaiting_result", "succeeded",
    "failed", "cancelled", "delegated",
}


@dataclass(frozen=True)
class TaskAttempt:
    attempt: int
    agent_id: str
    status: str
    result: AgentResult | None = None
    error: str = ""


@dataclass
class TaskResult:
    task_id: str
    status: str
    attempts: tuple[TaskAttempt, ...] = ()
    result: AgentResult | None = None
    next_agent_id: str = ""
    async_job_id: str = ""
    error: str = ""


@dataclass(frozen=True)
class OrchestratorDecision:
    action: str
    next_state: str
    reason: str = ""


def decide_task(
    task: TaskResult,
    *,
    max_attempts: int,
    delegate_agent_id: str = "",
) -> OrchestratorDecision:
    if task.status in {"succeeded", "cancelled", "delegated"}:
        return OrchestratorDecision("stop", task.status)
    if task.status == "awaiting_result":
        return OrchestratorDecision("wait", "awaiting_result")
    if task.status == "failed":
        if len(task.attempts) < max_attempts:
            return OrchestratorDecision("retry", "retry")
        if delegate_agent_id and not task.next_agent_id:
            return OrchestratorDecision("delegate", "delegated", delegate_agent_id)
        return OrchestratorDecision("stop", "failed")
    return OrchestratorDecision("stop", task.status)


class BoundedAgentLoop:
    def __init__(self, *, max_attempts: int = 3) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        self.max_attempts = int(max_attempts)

    def run(
        self,
        agent: Any,
        task: dict[str, Any],
        *,
        task_id: str,
        delegate_agent: Any | None = None,
        delegate_agent_id: str = "",
    ) -> TaskResult:
        attempts: list[TaskAttempt] = []
        error = ""
        agent_id = str(agent.manifest.agent_id)
        for index in range(1, self.max_attempts + 1):
            try:
                result = agent.execute(task)
            except Exception as exc:  # noqa: BLE001 - attempt is recorded
                error = f"{type(exc).__name__}: {exc}"
                attempts.append(TaskAttempt(index, agent_id, "failed", error=error))
                continue
            if result.status == "completed":
                attempts.append(TaskAttempt(index, agent_id, "completed", result=result))
                return TaskResult(task_id, "succeeded", tuple(attempts), result=result)
            if result.status == "cancelled":
                attempts.append(TaskAttempt(index, agent_id, "cancelled", result=result))
                return TaskResult(task_id, "cancelled", tuple(attempts), result=result)
            error = result.error or f"agent status: {result.status}"
            attempts.append(TaskAttempt(index, agent_id, "failed", result=result, error=error))

        if delegate_agent is not None:
            target = delegate_agent_id or str(delegate_agent.manifest.agent_id)
            try:
                delegated = delegate_agent.execute(task)
                if delegated.status == "completed":
                    return TaskResult(
                        task_id, "delegated", tuple(attempts), result=delegated,
                        next_agent_id=target,
                    )
                if delegated.status == "cancelled":
                    return TaskResult(
                        task_id, "cancelled", tuple(attempts), result=delegated,
                        next_agent_id=target, error=delegated.error,
                    )
                return TaskResult(
                    task_id, "failed", tuple(attempts), result=delegated,
                    next_agent_id=target, error=delegated.error or "delegate failed",
                )
            except Exception as exc:  # noqa: BLE001
                return TaskResult(
                    task_id, "failed", tuple(attempts),
                    next_agent_id=target, error=f"{type(exc).__name__}: {exc}",
                )
        return TaskResult(task_id, "failed", tuple(attempts), error=error)


@dataclass(frozen=True)
class _AsyncJob:
    job_id: str
    task_id: str
    agent_id: str


class AsyncResultInbox:
    """Explicit callback inbox for async job results."""

    def __init__(self) -> None:
        self._pending: dict[str, _AsyncJob] = {}

    def register(self, job_id: str, task_id: str, agent_id: str) -> None:
        if job_id in self._pending:
            raise ValueError(f"duplicate job_id: {job_id}")
        self._pending[job_id] = _AsyncJob(job_id, task_id, agent_id)

    def pending(self) -> list[str]:
        return sorted(self._pending)

    def complete(
        self,
        job_id: str,
        *,
        result: AgentResult | None = None,
        error: str = "",
    ) -> TaskResult:
        job = self._pending.pop(job_id, None)
        if job is None:
            raise KeyError(f"unknown async job: {job_id}")
        if result is None:
            status = "failed"
            error = error or "async job returned no result"
        elif result.status == "completed":
            status = "succeeded"
        elif result.status == "cancelled":
            status = "cancelled"
        else:
            status = "failed"
            error = error or result.error or "async job failed"
        attempt = TaskAttempt(1, job.agent_id, status, result=result, error=error)
        return TaskResult(
            job.task_id, status, (attempt,), result=result,
            async_job_id=job_id, error=error,
        )
