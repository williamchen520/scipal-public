"""P0.12 inner Agent loop and outer Orchestrator protocol tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from services.agents.contracts import AgentResult
from services.runtime.agent_loop import (
    AsyncResultInbox,
    BoundedAgentLoop,
    TaskAttempt,
    TaskResult,
    decide_task,
)


def _result(agent_id: str, *, status: str = "completed", error: str = "") -> AgentResult:
    return AgentResult.from_dict({
        "result_id": "res_1",
        "run_id": "run_1",
        "agent_id": agent_id,
        "agent_version": "0.1.0",
        "manifest_hash": "a" * 64,
        "subject_ref": {"subject_type": "run", "subject_id": "run_1"},
        "status": status,
        "actual": {"ok": True},
        "evidence_refs": [{
            "source_kind": "computed", "document_id": "run_1",
            "anchor": {"run_id": "run_1"}, "quote": "ok",
        }] if status == "completed" else [],
        "error": error,
    })


class _Agent:
    def __init__(self, agent_id: str, *, fail_times: int = 0) -> None:
        self.manifest = SimpleNamespace(agent_id=agent_id)
        self.fail_times = fail_times
        self.calls = 0

    def execute(self, task):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("transient failure")
        return _result(self.manifest.agent_id)


class AgentLoopProtocolTest(unittest.TestCase):
    def test_bounded_inner_loop_retries_then_succeeds(self):
        agent = _Agent("agent_a", fail_times=2)
        result = BoundedAgentLoop(max_attempts=3).run(
            agent, {"task": 1}, task_id="task_a",
        )
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(agent.calls, 3)
        self.assertEqual([item.status for item in result.attempts], ["failed", "failed", "completed"])

    def test_cross_agent_delegation_is_explicit_and_bounded(self):
        primary = _Agent("agent_a", fail_times=99)
        delegate = _Agent("agent_b")
        result = BoundedAgentLoop(max_attempts=2).run(
            primary, {"task": 1}, task_id="task_a", delegate_agent=delegate,
        )
        self.assertEqual(result.status, "delegated")
        self.assertEqual(result.next_agent_id, "agent_b")
        self.assertEqual(primary.calls, 2)
        self.assertEqual(delegate.calls, 1)

    def test_orchestrator_decision_state_machine(self):
        retry_task = TaskResult("t", "failed", (TaskAttempt(1, "a", "failed", error="x"),))
        self.assertEqual(
            decide_task(retry_task, max_attempts=3).action, "retry",
        )
        exhausted = TaskResult(
            "t", "failed",
            tuple(TaskAttempt(i, "a", "failed", error="x") for i in range(1, 3)),
        )
        decision = decide_task(exhausted, max_attempts=2, delegate_agent_id="agent_b")
        self.assertEqual((decision.action, decision.next_state), ("delegate", "delegated"))
        self.assertEqual(
            decide_task(TaskResult("t", "awaiting_result"), max_attempts=2).action,
            "wait",
        )
        self.assertEqual(
            decide_task(TaskResult("t", "succeeded"), max_attempts=2).action,
            "stop",
        )

    def test_async_result_inbox_callback(self):
        inbox = AsyncResultInbox()
        inbox.register("job_1", "task_a", "agent_a")
        self.assertEqual(inbox.pending(), ["job_1"])
        result = inbox.complete("job_1", result=_result("agent_a"))
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.async_job_id, "job_1")
        self.assertEqual(inbox.pending(), [])
        with self.assertRaises(KeyError):
            inbox.complete("job_missing")


if __name__ == "__main__":
    unittest.main()
