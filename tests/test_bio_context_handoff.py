"""BioContextPack provider handoff tests."""
from __future__ import annotations

import json
import unittest

from services.agents.bio_code import (
    CodeAuthoringError,
    CodeAuthoringRequest,
    LocalCodeAuthoringProvider,
)
from services.agents.bio_context_handoff import provider_handoff
from services.runtime.bio_context import ContextPackError, build_context_pack

HITS = [{
    "unit_id": "u1", "symbol_name": "normalize", "path": "src/a.py",
    "start_line": 1, "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1", "package_version": "1.0",
}]


def _pack():
    return build_context_pack(
        workspace_id="ws_1", case_id="case_1", stage="plan",
        policy_version="bio-context-v0.1", data_class="public",
        token_budget=1000, tokens_used=100, evidence_refs=["ev_1"],
        nodes=[{
            "node_id": "case", "layer": "semantic", "type": "case_context",
            "label": "case_1", "attributes": {"raw": "must-not-leak"},
        }],
    )


class BioContextHandoffTests(unittest.TestCase):
    def test_same_context_for_each_provider(self):
        pack = _pack()
        seen = []
        for name in ("local_model", "dsh", "tool_gateway"):
            handoff = provider_handoff(pack, provider=name)
            seen.append(handoff["context"]["context_digest"])
            self.assertFalse(handoff["authority_access"])
            self.assertTrue(handoff["tool_gateway_required"])
            self.assertEqual(handoff["provider"], name)
            self.assertNotIn("must-not-leak", json.dumps(handoff))
        self.assertEqual(seen, [pack["context_digest"]] * 3)

    def test_code_provider_injects_bounded_context(self):
        captured = {}
        completion = json.dumps({
            "summary": "adds normalize",
            "files": [{"path": "src/a.py", "content": "def normalize(x):\n    return x\n"}],
            "citations": ["E1"],
        })

        def complete(system, user):
            captured["user"] = user
            return completion

        provider = LocalCodeAuthoringProvider(
            lambda query, top_k: HITS, complete, provider="local_model",
        )
        pack = _pack()
        proposal = provider.propose(CodeAuthoringRequest(
            task="add normalize", context_pack=pack,
        ))
        self.assertTrue(proposal.proposal_id)
        self.assertIn(pack["context_digest"], captured["user"])
        self.assertIn('"authority_access": false', captured["user"])

    def test_invalid_context_pack_is_rejected_by_provider(self):
        provider = LocalCodeAuthoringProvider(
            lambda query, top_k: HITS, lambda system, user: "{}",
        )
        with self.assertRaises(CodeAuthoringError):
            provider.propose(CodeAuthoringRequest(
                task="add normalize", context_pack={"context_id": "broken"},
            ))

    def test_handoff_rejects_invalid_pack(self):
        with self.assertRaises(ContextPackError):
            provider_handoff({"context_id": "broken"}, provider="local_model")


if __name__ == "__main__":
    unittest.main()
