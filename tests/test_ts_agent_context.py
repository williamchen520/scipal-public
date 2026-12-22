"""TS Agent Context Anchor contract tests."""
from __future__ import annotations

import unittest

from services.runtime.bio_context import ContextPackError, build_context_pack
from services.runtime.ts_agent_context import (
    anchor_digest,
    build_context_anchor,
    validate_context_anchor,
)


def _pack():
    return build_context_pack(
        workspace_id="ws_1", case_id="case_1", task_id="task_1", run_id="run_1",
        stage="code", policy_version="bio-context-v0.1", data_class="public",
        token_budget=1000, evidence_refs=["ev_1"],
        versions={"tool": "scanpy@1.0.0"},
        nodes=[{
            "node_id": "case:case_1", "layer": "semantic",
            "type": "case_context", "label": "case_1",
        }],
    )


class TsAgentContextTests(unittest.TestCase):
    def test_anchor_preserves_ids_evidence_and_forbidden_actions(self):
        anchor = build_context_anchor(
            _pack(), critical_parameters=["min_genes"],
            allowed_tools=["code.search"],
        )
        self.assertEqual(validate_context_anchor(anchor), [])
        self.assertEqual(anchor["context_digest"], _pack()["context_digest"])
        self.assertEqual(anchor["task_id"], "task_1")
        self.assertEqual(anchor["tool_release"], "scanpy@1.0.0")
        self.assertEqual(anchor["evidence_refs"], ["ev_1"])
        self.assertEqual(anchor["allowed_tools"], ["code.search"])
        self.assertIn("approve", anchor["forbidden_actions"])
        self.assertEqual(anchor["anchor_digest"], anchor_digest(anchor))

    def test_invalid_pack_and_tampered_anchor_are_rejected(self):
        with self.assertRaises(ContextPackError):
            build_context_anchor({"context_id": "broken"})
        anchor = build_context_anchor(_pack())
        anchor["context_digest"] = "sha256:tampered"
        self.assertTrue(any("anchor_digest" in error
                            for error in validate_context_anchor(anchor)))

    def test_anchor_rejects_raw_payload_keys(self):
        anchor = build_context_anchor(_pack())
        anchor["raw"] = "must-not-leak"
        errors = validate_context_anchor(anchor)
        self.assertTrue(any("forbidden anchor key" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
