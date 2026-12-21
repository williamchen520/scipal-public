"""BioContextPack stage-policy tests."""
from __future__ import annotations

import unittest

from services.runtime.bio_context import (
    ContextPackError,
    build_context_pack,
    context_digest,
    validate_context_pack,
)
from services.runtime.bio_context_policies import apply_stage_policy


def _node(node_id, node_type, layer="semantic", **attributes):
    return {
        "node_id": node_id, "layer": layer, "type": node_type,
        "label": node_id, "attributes": attributes,
    }


class BioContextPolicyTests(unittest.TestCase):
    def _pack(self, **overrides):
        return build_context_pack(
            workspace_id="ws_1", case_id="case_1", stage="plan",
            policy_version="bio-context-v0.1", data_class="public",
            token_budget=5000,
            nodes=[
                _node("case", "case_context", objective="QC", raw="secret"),
                _node("evidence", "evidence_ref", ref="ev_1"),
                _node("tool", "tool_release", tool_id="scanpy.qc"),
                _node("unrelated", "unrelated_type", data="raw"),
            ],
            edges=[
                {"src": "evidence", "dst": "case", "relation": "ground"},
                {"src": "unrelated", "dst": "case", "relation": "step_link"},
            ],
            evidence_refs=["ev_1"],
            versions={"case": "v1"},
            freshness={"generated_at": "2026-12-21T00:00:00+00:00"},
            **overrides,
        )

    def test_policy_selects_required_nodes_and_filters_unrelated(self):
        pack = self._pack()
        result = apply_stage_policy(pack, stage="plan", token_budget=2000)
        types = {node["type"] for node in result["nodes"]}
        self.assertIn("case_context", types)
        self.assertNotIn("unrelated_type", types)
        self.assertEqual(result["nodes"][0]["type"], "case_context")
        self.assertEqual(result["evidence_refs"], ["ev_1"])
        self.assertEqual(result["stage"], "plan")
        self.assertEqual(result["token_budget"], 2000)
        self.assertLessEqual(result["tokens_used"], 2000)
        self.assertEqual(context_digest(result), result["context_digest"])
        self.assertEqual(validate_context_pack(result), [])

    def test_policy_redacts_raw_attributes(self):
        result = apply_stage_policy(self._pack(), stage="plan")
        case = next(node for node in result["nodes"] if node["node_id"] == "case")
        self.assertNotIn("raw", case["attributes"])
        self.assertNotIn("raw", {key for node in result["nodes"] for key in node})

    def test_missing_required_type_is_rejected(self):
        with self.assertRaises(ContextPackError):
            name = "plan"
            pack = build_context_pack(
                workspace_id="ws_1", case_id="case_1", stage=name,
                policy_version="v1", data_class="public", token_budget=1000,
                nodes=[_node("unrelated", "unrelated_type")],
            )
            apply_stage_policy(pack, stage=name)


if __name__ == "__main__":
    unittest.main()
