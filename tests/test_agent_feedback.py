"""C3 tests: arbitration feedback routing."""
from __future__ import annotations

import unittest

from services.agents.contracts import AgentManifest, AgentResult
from services.agents.feedback import FeedbackRouter
from services.arbitration.contracts import ArbitrationFeedback

HASH = "f" * 64


def _manifest():
    return AgentManifest.from_dict(
        {
            "agent_id": "bio_runner",
            "version": "0.1.0",
            "kind": "analysis",
            "engine_ref": "local:bio",
            "execution_adapter": "local",
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
            "state_schema": {"type": "object"},
            "adjustable_parameters": [
                {"name": "clustering.resolution", "type": "number", "target_step": "clustering", "min": 0.2, "max": 2.0}
            ],
        }
    )


def _feedback(**overrides):
    data = {
        "feedback_id": "fb_1",
        "case_id": "case_1",
        "target_agent_id": "bio_runner",
        "target_step": "clustering",
        "parameter": "clustering.resolution",
        "suggested_value": 1.0,
        "requires_human": False,
    }
    data.update(overrides)
    return ArbitrationFeedback(**data)


class FakeHandler:
    def apply(self, feedback):
        return AgentResult.from_dict(
            {
                "result_id": "res_fb",
                "run_id": "run_2",
                "agent_id": "bio_runner",
                "agent_version": "0.1.0",
                "manifest_hash": HASH,
                "subject_ref": {"subject_type": "run", "subject_id": "run_2"},
                "status": "completed",
                "actual": {"resolution": 1.0},
                "evidence_refs": [{"source_kind": "computed", "document_id": "run_2", "anchor": {"run_id": "run_2"}}],
            }
        )


class FeedbackRouterTest(unittest.TestCase):
    def test_apply_within_bounds(self):
        router = FeedbackRouter()
        router.register("bio_runner", FakeHandler())
        outcome = router.route(_feedback(), _manifest())
        self.assertTrue(outcome.applied)
        self.assertEqual(outcome.result.result_id, "res_fb")

    def test_out_of_bounds_rejected(self):
        router = FeedbackRouter()
        router.register("bio_runner", FakeHandler())
        outcome = router.route(_feedback(suggested_value=3.0), _manifest())
        self.assertFalse(outcome.applied)
        self.assertIn("bounds", outcome.reason)

    def test_human_required(self):
        router = FeedbackRouter()
        router.register("bio_runner", FakeHandler())
        outcome = router.route(_feedback(requires_human=True), _manifest())
        self.assertFalse(outcome.applied)
        self.assertIn("human", outcome.reason)

    def test_unknown_parameter_rejected(self):
        router = FeedbackRouter()
        router.register("bio_runner", FakeHandler())
        outcome = router.route(_feedback(parameter="unknown"), _manifest())
        self.assertFalse(outcome.applied)


if __name__ == "__main__":
    unittest.main()
