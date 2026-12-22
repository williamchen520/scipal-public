"""TS Agent explicit re-handoff flow tests."""
from __future__ import annotations

import unittest
from unittest import mock

from services.runtime.bio_context import build_context_pack
from services.runtime.ts_agent_context import build_context_anchor
from services.runtime.ts_agent_rehandoff import RehandoffError, rehandoff_from_snapshot


def _snapshot():
    pack = build_context_pack(
        workspace_id="ws_1", case_id="case_1", task_id="task_1",
        run_id="run_1", stage="code", policy_version="v1",
        data_class="public", token_budget=1000, evidence_refs=["ev_1"],
        nodes=[{"node_id": "case:case_1", "layer": "semantic",
                "type": "case_context", "label": "case_1"}],
    )
    return {
        "snapshot_id": "ctxsnap_1",
        "snapshot_json": pack,
        "anchor_json": build_context_anchor(pack),
    }


class TsAgentRehandoffTests(unittest.TestCase):
    def test_rehandoff_returns_same_pack_and_anchor(self):
        snapshot = _snapshot()
        with mock.patch(
            "services.runtime.ts_agent_rehandoff.get_snapshot",
            return_value=snapshot,
        ):
            result = rehandoff_from_snapshot(
                "ctxsnap_1", provider="ts_agent", allowed_tools=["code.search"],
            )
        self.assertEqual(result["reason"], "rehandoff_after_compaction_failure")
        self.assertEqual(result["anchor"]["context_digest"],
                         snapshot["snapshot_json"]["context_digest"])
        self.assertEqual(result["handoff"]["context"]["context_digest"],
                         snapshot["snapshot_json"]["context_digest"])
        self.assertFalse(result["handoff"]["authority_access"])

    def test_expired_snapshot_is_unavailable(self):
        with mock.patch(
            "services.runtime.ts_agent_rehandoff.get_snapshot",
            return_value=None,
        ), self.assertRaises(RehandoffError) as ctx:
            rehandoff_from_snapshot("missing", provider="ts_agent")
        self.assertEqual(ctx.exception.code, "snapshot_unavailable")

    def test_snapshot_digest_mismatch_is_rejected(self):
        snapshot = _snapshot()
        snapshot["anchor_json"]["context_digest"] = "sha256:different"
        with mock.patch(
            "services.runtime.ts_agent_rehandoff.get_snapshot",
            return_value=snapshot,
        ), self.assertRaises(RehandoffError):
            rehandoff_from_snapshot("ctxsnap_1", provider="ts_agent")


if __name__ == "__main__":
    unittest.main()
