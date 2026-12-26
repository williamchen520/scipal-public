"""Fixed-step Scanpy Agent adapter tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.agents.builtin import build_agent_registry
from services.agents.builtin_agents.scanpy_step import ScanpyStepAgent


class ScanpyStepAgentTest(unittest.TestCase):
    def test_registered_in_builtin_registry(self):
        self.assertIsInstance(
            build_agent_registry().get("scanpy_step"),
            ScanpyStepAgent,
        )

    def test_execute_delegates_to_runner_and_returns_agent_result(self):
        runner_result = {
            "step_id": "qc",
            "output_path": "checkpoint.h5ad",
            "metrics_path": "metrics.json",
            "output_sha256": "sha256:" + "a" * 64,
            "metrics": {"n_obs": 10},
            "artifact_refs": [{
                "artifact_id": "qc",
                "sha256": "sha256:" + "a" * 64,
                "media_type": "application/x-h5ad",
                "role": "output",
            }],
        }
        with mock.patch(
            "services.agents.builtin_agents.scanpy_step.ScanpyLocalRunner"
        ) as runner_cls:
            runner_cls.return_value.execute_step.return_value = runner_result
            result = ScanpyStepAgent().execute({
                "run_id": "run_1",
                "step_id": "qc",
                "input_path": "input.h5ad",
                "data_path": "input.h5ad",
                "params": {"min_genes": 200},
            })
            runner_cls.return_value.execute_step.assert_called_once()
            self.assertEqual(
                runner_cls.return_value.execute_step.call_args.args[0], "qc"
            )
        self.assertEqual(result.agent_id, "scanpy_step")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.actual["step_id"], "qc")
        self.assertEqual(result.artifact_refs[0].artifact_id, "qc")

    def test_step_id_is_required(self):
        with self.assertRaises(ValueError):
            ScanpyStepAgent().execute({"input_path": "input.h5ad"})


if __name__ == "__main__":
    unittest.main()
