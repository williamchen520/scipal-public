"""BioContextPack contract tests."""
from __future__ import annotations

import unittest

from services.runtime.bio_context import (
    ContextPackError,
    build_context_pack,
    context_digest,
    validate_context_pack,
)


class BioContextPackTests(unittest.TestCase):
    def _pack(self):
        return build_context_pack(
            workspace_id="ws_1",
            case_id="case_1",
            task_id="task_1",
            run_id="run_1",
            stage="plan",
            policy_version="bio-context-v0.1",
            data_class="public",
            token_budget=1000,
            tokens_used=200,
            evidence_refs=["ev_1"],
            versions={"case": "v1", "tool_release": "scanpy@1.0.0"},
            freshness={"generated_at": "2026-12-21T00:00:00+00:00"},
            nodes=[{
                "node_id": "n1",
                "layer": "semantic",
                "type": "tool_doc",
                "label": "scanpy",
            }],
            edges=[{
                "src": "n1", "dst": "n2", "relation": "ground",
                "provenance": "tool_docs",
            }],
        )

    def test_build_valid_pack_and_digest(self):
        pack = self._pack()
        self.assertTrue(pack["context_id"].startswith("ctx_"))
        self.assertEqual(validate_context_pack(pack), [])
        self.assertEqual(context_digest(pack), pack["context_digest"])

    def test_rejects_unknown_stage_and_budget_overrun(self):
        with self.assertRaises(ContextPackError):
            build_context_pack(
                workspace_id="ws_1", case_id="case_1", stage="unknown",
                policy_version="v1", data_class="public", token_budget=100,
            )
        with self.assertRaises(ContextPackError):
            build_context_pack(
                workspace_id="ws_1", case_id="case_1", stage="plan",
                policy_version="v1", data_class="public",
                token_budget=100, tokens_used=101,
            )

    def test_rejects_bad_node_and_edge_contracts(self):
        pack = self._pack()
        pack["nodes"].append({
            "node_id": "n2", "layer": "unknown", "type": "tool_doc",
        })
        pack["edges"].append({"src": "", "dst": "n1", "relation": "ground"})
        errors = validate_context_pack(pack)
        self.assertTrue(any("node layer" in error for error in errors))
        self.assertTrue(any("edge src and dst" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
