"""Production worker plugin_dag + Orchestrator wiring tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from services.runtime.orchestrator import PluginResult
from services.scheduler import worker


class PluginDagWorkerTest(unittest.TestCase):
    def test_worker_builds_invocations_and_uses_orchestrator(self):
        fake_result = {
            "ok": True,
            "order": ["a", "b"],
            "correlation_id": "run_1",
            "results": [
                PluginResult(invocation_id="a", status="succeeded", plugin_id="echo"),
                PluginResult(invocation_id="b", status="succeeded", plugin_id="echo"),
            ],
        }
        with mock.patch.object(worker, "PluginRegistry"), \
             mock.patch.object(worker, "PluginRunner"), \
             mock.patch.object(worker, "Orchestrator") as orchestrator_cls:
            orchestrator_cls.return_value.run_dag.return_value = fake_result
            result = worker.execute_plugin_dag(
                {
                    "nodes": [
                        {
                            "invocation_id": "a",
                            "plugin_id": "echo",
                            "input": {"text": "hi"},
                            "evidence_refs": ["e1"],
                            "human_gate": "human_review",
                        },
                        {
                            "invocation_id": "b",
                            "capability": "echo",
                            "payload": {"text": "next"},
                            "depends_on": ["a"],
                        },
                    ]
                },
                task_id="task_1",
                run_id="run_1",
            )
            run_dag = orchestrator_cls.return_value.run_dag
            run_dag.assert_called_once()
            invocations = run_dag.call_args.args[0]
            self.assertEqual([item.invocation_id for item in invocations], ["a", "b"])
            self.assertEqual(invocations[0].payload, {"text": "hi"})
            self.assertEqual(invocations[0].evidence_refs, ("e1",))
            self.assertEqual(invocations[0].human_gate, "human_review")
            self.assertEqual(invocations[1].depends_on, ("a",))
            self.assertEqual(run_dag.call_args.kwargs["task_id"], "task_1")
            self.assertEqual(run_dag.call_args.kwargs["correlation_id"], "run_1")
            self.assertEqual(
                orchestrator_cls.call_args.kwargs["audit_sink"],
                worker._plugin_audit_sink,
            )
        self.assertEqual(result["kind"], "plugin_dag")
        self.assertTrue(result["ok"])
        self.assertEqual(result["order"], ["a", "b"])
        self.assertEqual(result["results"][0]["invocation_id"], "a")

    def test_plugin_dag_requires_nodes(self):
        with self.assertRaises(ValueError):
            worker.execute_plugin_dag({}, task_id="task_1")


if __name__ == "__main__":
    unittest.main()
