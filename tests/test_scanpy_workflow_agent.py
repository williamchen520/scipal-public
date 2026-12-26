"""Fixed PBMC3K Scanpy workflow Agent adapter tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.agents.builtin import build_agent_registry
from services.agents.builtin_agents.scanpy_workflow import ScanpyWorkflowAgent


def _step(step_id: str) -> dict:
    return {
        "step_id": step_id,
        "artifact_refs": [{
            "artifact_id": step_id,
            "sha256": "sha256:" + "a" * 64,
            "media_type": "application/x-h5ad",
            "role": "output",
        }],
        "metrics": {"step": step_id},
    }


class ScanpyWorkflowAgentTest(unittest.TestCase):
    def test_registered_in_builtin_registry(self):
        self.assertIsInstance(
            build_agent_registry().get("scanpy_workflow"),
            ScanpyWorkflowAgent,
        )

    def test_execute_runs_contract_with_approved_nodes(self):
        with mock.patch(
            "services.agents.builtin_agents.scanpy_workflow.ScanpyLocalRunner"
        ) as runner_cls:
            runner_cls.return_value.run_contract.return_value = {
                "status": "completed",
                "output_path": "markers.h5ad",
                "results": [_step("load"), _step("markers")],
            }
            result = ScanpyWorkflowAgent().execute({
                "run_id": "run_1",
                "data_path": "input.h5ad",
                "approved_nodes": ["qc", "cluster", "markers"],
            })
            call = runner_cls.return_value.run_contract.call_args
            self.assertEqual(call.kwargs["approved_nodes"], {"qc", "cluster", "markers"})
            self.assertTrue(call.kwargs["stop_at_gate"])
        self.assertEqual(result.agent_id, "scanpy_workflow")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.actual["step_ids"], ["load", "markers"])
        self.assertEqual(len(result.artifact_refs), 2)

    def test_awaiting_gate_is_failed_closed(self):
        with mock.patch(
            "services.agents.builtin_agents.scanpy_workflow.ScanpyLocalRunner"
        ) as runner_cls:
            runner_cls.return_value.run_contract.return_value = {
                "status": "awaiting_approval",
                "waiting_for": "qc",
                "results": [],
            }
            with self.assertRaises(ValueError) as ctx:
                ScanpyWorkflowAgent().execute({
                    "data_path": "input.h5ad",
                })
        self.assertIn("qc", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
