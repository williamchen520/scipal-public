"""SAG2 local decision-model tests."""
from __future__ import annotations

import unittest

from services.search.sag2_decision import LocalLLMDecisionModel
from services.search.sag2_expansion import Sag2Candidate


class _FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = 0
        self.prompts: list[str] = []

    def chat_json(self, system_prompt, user_prompt, **kwargs):
        self.calls += 1
        self.prompts.append(user_prompt)
        return self.response


class Sag2DecisionTests(unittest.TestCase):
    def test_scores_are_filtered_to_candidate_ids(self):
        client = _FakeClient({"scores": {"p1": 0.8, "p2": 0.4, "unknown": 1.0}})
        model = LocalLLMDecisionModel(client=client, data_class="public")
        scores = model(
            "alpha?",
            ["context"],
            [Sag2Candidate("p1", "alpha"), Sag2Candidate("p2", "beta")],
        )
        self.assertEqual(scores, {"p1": 0.8, "p2": 0.4})
        self.assertEqual(model.calls, 1)
        self.assertIn("p1", client.prompts[0])

    def test_invalid_response_is_empty(self):
        model = LocalLLMDecisionModel(client=_FakeClient({"scores": []}), data_class="public")
        self.assertEqual(model("q", [], [Sag2Candidate("p1", "text")]), {})


if __name__ == "__main__":
    unittest.main()
