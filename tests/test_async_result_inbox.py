"""Durable AsyncResultInbox and production async agent task tests."""

from __future__ import annotations

import unittest
from dataclasses import asdict
from types import SimpleNamespace
from unittest import mock

from services.agents.contracts import AgentResult
from services.runtime.agent_loop import TaskResult
from services.runtime.async_inbox import DurableAsyncResultInbox
from services.scheduler import worker


def _result() -> AgentResult:
    return AgentResult.from_dict({
        "result_id": "res_async",
        "run_id": "run_1",
        "agent_id": "reference_clustering",
        "agent_version": "0.1.0",
        "manifest_hash": "a" * 64,
        "subject_ref": {"subject_type": "run", "subject_id": "run_1"},
        "status": "completed",
        "actual": {"clusters": 4},
        "evidence_refs": [{
            "source_kind": "computed", "document_id": "run_1",
            "anchor": {"run_id": "run_1"}, "quote": "ok",
        }],
    })


class _Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value

    def fetchall(self):
        return self.value


class _Conn:
    def __init__(self):
        self.jobs = {}

    def execute(self, sql, params=()):
        if sql.startswith("INSERT INTO agent_async_jobs"):
            job_id, task_id, agent_id = params
            self.jobs.setdefault(job_id, {
                "job_id": job_id, "task_id": task_id, "agent_id": agent_id,
                "status": "pending", "result_json": None, "error": "",
            })
            return _Result(None)
        if sql.startswith("SELECT job_id FROM agent_async_jobs WHERE status='pending'"):
            return _Result([
                {"job_id": key} for key, row in sorted(self.jobs.items())
                if row["status"] == "pending"
            ])
        if sql.startswith("SELECT * FROM agent_async_jobs WHERE job_id"):
            return _Result(self.jobs.get(params[0]))
        if sql.startswith("UPDATE agent_async_jobs SET status=%s"):
            status, result_json, error, job_id = params
            row = self.jobs[job_id]
            row.update(status=status, result_json=result_json, error=error)
            return _Result(dict(row))
        return _Result(None)

    def commit(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class DurableAsyncInboxTest(unittest.TestCase):
    def test_register_poll_and_complete(self):
        conn = _Conn()
        inbox = DurableAsyncResultInbox(connection_factory=lambda: conn)
        inbox.register("job_1", "task_1", "reference_clustering")
        self.assertEqual(inbox.pending(), ["job_1"])
        self.assertIsNone(inbox.poll("job_1"))
        completed = inbox.complete("job_1", result=_result())
        self.assertEqual(completed.status, "succeeded")
        self.assertEqual(completed.task_id, "task_1")
        self.assertEqual(completed.result.agent_id, "reference_clustering")
        self.assertEqual(inbox.pending(), [])
        self.assertEqual(inbox.complete("job_1", result=_result()).status, "succeeded")

    def test_unknown_job_raises(self):
        inbox = DurableAsyncResultInbox(connection_factory=lambda: _Conn())
        with self.assertRaises(KeyError):
            inbox.poll("missing")


class AsyncAgentWorkerTest(unittest.TestCase):
    def test_agent_async_registers_and_awaits(self):
        inbox = mock.Mock()
        inbox.poll.return_value = None
        with mock.patch.object(worker, "DurableAsyncResultInbox", return_value=inbox):
            result = worker.execute_agent_async(
                {"job_id": "job_1"}, task_id="task_1", run_id="run_1",
            )
        inbox.register.assert_called_once_with(
            "job_1", "task_1", "reference_clustering"
        )
        self.assertEqual(result["status"], "awaiting_result")

    def test_agent_async_resumes_completed_result(self):
        inbox = mock.Mock()
        inbox.poll.return_value = TaskResult("task_1", "succeeded")
        with mock.patch.object(worker, "DurableAsyncResultInbox", return_value=inbox):
            result = worker.execute_agent_async({}, task_id="task_1")
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["kind"], "agent_async")

    def test_async_result_task_completes_job_and_requeues_target(self):
        inbox = mock.Mock()
        inbox.get_job.return_value = {"task_id": "target_task", "status": "pending"}
        inbox.complete.return_value = SimpleNamespace(
            task_id="target_task", status="succeeded",
        )
        core = mock.MagicMock()
        core.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = {
            "task_id": "target_task", "status": "awaiting_result",
        }
        with mock.patch.object(worker, "DurableAsyncResultInbox", return_value=inbox), \
             mock.patch.object(worker, "core_connection", core):
            result = worker.execute_agent_async_result(
                {
                    "job_id": "job_1",
                    "target_task_id": "target_task",
                    "result": asdict(_result()),
                },
                task_id="callback_task",
            )
        self.assertEqual(result["kind"], "agent_async_result")
        self.assertEqual(result["target_task_id"], "target_task")
        inbox.complete.assert_called_once()

    def test_async_result_task_rejects_mismatched_target(self):
        inbox = mock.Mock()
        inbox.get_job.return_value = {"task_id": "other_task", "status": "pending"}
        with mock.patch.object(worker, "DurableAsyncResultInbox", return_value=inbox):
            with self.assertRaises(ValueError):
                worker.execute_agent_async_result(
                    {"job_id": "job_1", "target_task_id": "target_task", "error": "x"},
                    task_id="callback_task",
                )


if __name__ == "__main__":
    unittest.main()
