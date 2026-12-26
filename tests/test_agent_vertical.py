"""C4 reference vertical: clustering resolution -> arbitration -> feedback -> rerun."""
from __future__ import annotations

import unittest

from services.agents.feedback import FeedbackRouter
from services.agents.intake import ArbitrationIntake
from services.agents.builtin_agents import ReferenceClusteringAgent
from services.arbitration.contracts import ArbitrationCase, ArbitrationDecision, ArbitrationFeedback, ArbitrationPolicy


class FakeService:
    def evaluate_subject(self, subject, positions):
        return ArbitrationDecision(case_id="case_ref", state="pending", conflict=True)

    def ensure_case(self, subject, positions, *, actor="system", reason=""):
        return ArbitrationCase("case_ref", subject, ArbitrationPolicy(), tuple(positions), actor)


class ReferenceVerticalTest(unittest.TestCase):
    def test_execute_intake_feedback_rerun(self):
        agent = ReferenceClusteringAgent()
        first = agent.execute({"run_id": "run_ref_1"})
        self.assertEqual(first.actual["resolution"], 0.8)
        self.assertEqual(first.actual["clusters"], 4)

        outcome = ArbitrationIntake(FakeService()).submit(first, agent.manifest)
        self.assertTrue(outcome.accepted)

        feedback = ArbitrationFeedback(
            feedback_id="fb_ref",
            case_id=outcome.case_id,
            target_agent_id=agent.manifest.agent_id,
            target_step="clustering",
            parameter="clustering.resolution",
            current_value=0.8,
            suggested_value=1.0,
            bounds=(0.2, 2.0),
            requires_human=False,
        )
        router = FeedbackRouter()
        router.register(agent.manifest.agent_id, agent)
        applied = router.route(feedback, agent.manifest)
        self.assertTrue(applied.applied)
        self.assertEqual(applied.result.actual["resolution"], 1.0)
        self.assertEqual(applied.result.actual["clusters"], 5)

    def test_feedback_out_of_bounds_rejected(self):
        agent = ReferenceClusteringAgent()
        feedback = ArbitrationFeedback(
            feedback_id="fb_bad",
            case_id="case_ref",
            target_agent_id=agent.manifest.agent_id,
            target_step="clustering",
            parameter="clustering.resolution",
            suggested_value=9.0,
            bounds=(0.2, 2.0),
            requires_human=False,
        )
        router = FeedbackRouter()
        router.register(agent.manifest.agent_id, agent)
        outcome = router.route(feedback, agent.manifest)
        self.assertFalse(outcome.applied)


if __name__ == "__main__":
    unittest.main()
