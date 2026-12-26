"""Non-reference BioFixtureAgent adapter tests."""

from __future__ import annotations

import unittest

from services.agents.builtin import build_agent_registry
from services.agents.builtin_agents.bio_fixture import BioFixtureAgent


class BioFixtureAgentTest(unittest.TestCase):
    def test_registered_in_builtin_registry(self):
        self.assertIsInstance(
            build_agent_registry().get("bio_fixture"),
            BioFixtureAgent,
        )

    def test_execute_returns_completed_agent_result(self):
        result = BioFixtureAgent().execute(
            {"run_id": "bio_run_1", "parameters": {"sample": "demo"}},
        )
        self.assertEqual(result.agent_id, "bio_fixture")
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.actual["fixture"])
        self.assertEqual(result.actual["run_status"], "completed")
        self.assertTrue(result.evidence_refs)


if __name__ == "__main__":
    unittest.main()
