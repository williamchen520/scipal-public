"""BioContextPack Stage II feedback tests."""
from __future__ import annotations

import unittest
from copy import deepcopy

from services.runtime.bio_context import (
    ContextPackError,
    build_context_pack,
    context_digest,
    validate_context_pack,
)
from services.runtime.bio_context_feedback import refine_context_pack


def _node(node_id, node_type, layer, **attributes):
    return {
        "node_id": node_id, "layer": layer, "type": node_type,
        "label": node_id, "attributes": attributes,
    }


class BioContextFeedbackTests(unittest.TestCase):
    def _pack(self):
        return build_context_pack(
            workspace_id="ws_1", case_id="case_1", stage="review",
            policy_version="bio-context-v0.1", data_class="public",
            token_budget=1000,
            nodes=[
                _node("skill_1", "candidate_skill", "procedural", status="candidate"),
                _node("skill_2", "candidate_skill", "procedural", status="approved"),
                _node("case", "case_context", "semantic"),
            ],
            versions={"case": "v1"},
        )

    def test_feedback_refines_candidate_only(self):
        pack = self._pack()
        original = deepcopy(pack)
        result = refine_context_pack(pack, [{
            "feedback_id": "fb_1", "kind": "human_rejection",
            "target_node_id": "skill_1", "reason": "wrong threshold",
            "evidence_refs": ["ev_9"],
        }])
        nodes = {node["node_id"]: node for node in result["nodes"]}
        self.assertEqual(nodes["skill_1"]["attributes"]["status"], "candidate_refined")
        self.assertEqual(nodes["skill_1"]["attributes"]["last_feedback_kind"], "human_rejection")
        self.assertEqual(nodes["skill_2"]["attributes"]["status"], "approved")
        self.assertIn("feedback:fb_1", nodes)
        self.assertTrue(any(edge["relation"] == "feedback" for edge in result["edges"]))
        self.assertEqual(context_digest(result), result["context_digest"])
        self.assertEqual(validate_context_pack(result), [])
        self.assertEqual(pack, original)

    def test_round_and_kind_are_bounded(self):
        with self.assertRaises(ContextPackError):
            refine_context_pack(self._pack(), [], round_number=3)
        with self.assertRaises(ContextPackError):
            refine_context_pack(self._pack(), [{
                "feedback_id": "fb_1", "kind": "auto_magic",
                "target_node_id": "skill_1",
            }])

    def test_unknown_target_is_rejected(self):
        with self.assertRaises(ContextPackError):
            refine_context_pack(self._pack(), [{
                "feedback_id": "fb_1", "kind": "incident",
                "target_node_id": "missing",
            }])


if __name__ == "__main__":
    unittest.main()
