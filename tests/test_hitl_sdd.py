"""HITL SDD invariants must stay present and coherent."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "contract" / "hitl.spec.json"
DOC = ROOT / "SDD.md"


class HitlSddTest(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(SPEC.read_text(encoding="utf-8"))
        self.doc = DOC.read_text(encoding="utf-8")

    def test_all_invariants_present(self):
        expected = [f"I{i}" for i in range(1, 12)]
        got = [item["id"] for item in self.spec["invariants"]]
        self.assertEqual(got, expected)
        for invariant_id in expected:
            self.assertIn(invariant_id, self.doc)

    def test_hitl_states_and_transitions(self):
        states = set(self.spec["hitl_states"])
        for source, target in self.spec["hitl_transitions"]:
            self.assertIn(source, states)
            self.assertIn(target, states)
        self.assertIn("disputed", states)
        self.assertIn("accepted_main", states)

    def test_scope_gate_order(self):
        self.assertEqual(
            self.spec["scope_gate"],
            ["working", "formal_requested", "formal_ready", "formal"],
        )

    def test_failure_paths(self):
        self.assertIn("execution", self.spec["failure_paths"])
        self.assertIn("mcp", self.spec["failure_paths"])
        self.assertIn("arbitration", self.spec["failure_paths"])

    def test_bio_agent_is_artifact_only(self):
        bio = self.spec["bio_agent"]
        self.assertEqual(bio["path"], "agent_plugins/bio/")
        self.assertFalse(bio["state_write"])
        self.assertEqual(bio["artifact"], "BioArtifact")
        self.assertEqual(bio["failure"], "BioFailure")
        self.assertEqual(bio["bridge"], "agent_plugins/_sdk/bridge.py")
        self.assertEqual(bio["scope_rejection"], "scope_rejected")


if __name__ == "__main__":
    unittest.main()
