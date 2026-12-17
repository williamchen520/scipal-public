"""Production worker agent_loop + BoundedAgentLoop wiring tests."""

from __future__ import annotations

import unittest

from services.scheduler import worker


class AgentLoopWorkerTest(unittest.TestCase):
    def test_agent_loop_runs_reference_agent(self):
        result = worker.execute_agent_loop(
            {"task": {"resolution": 0.8}, "max_attempts": 2},
            task_id="task_1",
            run_id="run_1",
        )
        self.assertEqual(result["kind"], "agent_loop")
        self.assertEqual(result["status"], "succeeded")
        inner = result["result"]
        self.assertEqual(inner["status"], "succeeded")
        self.assertEqual(inner["result"]["agent_id"], "reference_clustering")
        self.assertEqual(inner["attempts"][0]["status"], "completed")

    def test_agent_loop_rejects_unknown_agent(self):
        with self.assertRaises(ValueError):
            worker.execute_agent_loop(
                {"agent_id": "missing_agent"}, task_id="task_1",
            )


if __name__ == "__main__":
    unittest.main()
