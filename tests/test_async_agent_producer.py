"""Local reference async producer bridge tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from services.agents.builtin import build_agent_registry
from services.agents.contracts import AgentResult
from scripts import async_agent_producer as producer


def _row(agent_id: str = "reference_clustering") -> dict:
    return {
        "job_id": "job_1",
        "task_id": "task_1",
        "agent_id": agent_id,
        "run_id": "run_1",
        "input_json": {"task": {"resolution": 0.8}},
    }


class _OtherAgent:
    manifest = SimpleNamespace(agent_id="other_agent")

    def execute(self, task):
        return AgentResult.from_dict({
            "result_id": "res_other",
            "run_id": str(task.get("run_id") or "run_1"),
            "agent_id": "other_agent",
            "agent_version": "0.1.0",
            "manifest_hash": "b" * 64,
            "subject_ref": {"subject_type": "run", "subject_id": "run_1"},
            "status": "completed",
            "actual": {"ok": True},
            "evidence_refs": [{
                "source_kind": "computed", "document_id": "run_1",
                "anchor": {"run_id": "run_1"}, "quote": "ok",
            }],
        })


class AsyncAgentProducerTest(unittest.TestCase):
    def test_build_result_uses_reference_agent(self):
        result = producer.build_result(_row())
        self.assertEqual(result["agent_id"], "reference_clustering")
        self.assertIn("clusters", result["actual"])

    def test_idempotency_key_is_stable(self):
        self.assertEqual(
            producer.idempotency_key("job_1"),
            "async_result:job_1",
        )

    def test_dry_run_reports_pending_jobs(self):
        with mock.patch.object(producer, "pending_jobs", return_value=[_row()]):
            results = producer.run_once(
                base_url="http://example.invalid", token="", limit=10, dry_run=True,
            )
        self.assertEqual(results[0]["job_id"], "job_1")
        self.assertTrue(results[0]["dry_run"])

    def test_unknown_agent_is_reported_without_blocking(self):
        with mock.patch.object(producer, "pending_jobs", return_value=[_row("other_agent")]):
            results = producer.run_once(
                base_url="http://example.invalid", token="", limit=10, dry_run=True,
            )
        self.assertIn("unknown async producer agent", results[0]["error"])

    def test_registered_non_reference_agent_is_supported(self):
        registry = build_agent_registry(extra_agents=[_OtherAgent()])
        result = producer.build_result(_row("other_agent"), registry=registry)
        self.assertEqual(result["agent_id"], "other_agent")

    def test_builtin_bio_fixture_producer_supported(self):
        result = producer.build_result(_row("bio_fixture"))
        self.assertEqual(result["agent_id"], "bio_fixture")


if __name__ == "__main__":
    unittest.main()
