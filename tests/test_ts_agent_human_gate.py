"""TS Agent gateway human gate tests."""
from __future__ import annotations

import unittest

from services.agents.ts_agent_human_gate import authorize_gateway_action
from services.governance.approvals import ApprovalError


class _Approvals:
    def __init__(self, error_code=""):
        self.error_code = error_code
        self.calls = []

    def use(self, approval_id, **kwargs):
        self.calls.append((approval_id, kwargs))
        if self.error_code:
            raise ApprovalError("denied", self.error_code)
        return object()


class TsAgentHumanGateTests(unittest.TestCase):
    def test_l0_is_allowed_without_approval(self):
        approvals = _Approvals()
        result = authorize_gateway_action(
            stage="code", tool_id="code.search", workspace_id="ws_1",
            approvals=approvals,
        )
        self.assertTrue(result["allowed"])
        self.assertFalse(result["requires_human"])
        self.assertEqual(approvals.calls, [])

    def test_l3_requires_human_approval(self):
        approvals = _Approvals()
        result = authorize_gateway_action(
            stage="code", tool_id="artifact.promote", workspace_id="ws_1",
            approvals=approvals,
        )
        self.assertFalse(result["allowed"])
        self.assertTrue(result["requires_human"])
        self.assertEqual(result["reason"], "human_approval_required")
        self.assertEqual(approvals.calls, [])

    def test_l3_with_approval_consumes_approval(self):
        approvals = _Approvals()
        result = authorize_gateway_action(
            stage="code", tool_id="artifact.promote", workspace_id="ws_1",
            approval_id="appr_1", action="artifact.promote",
            target_type="artifact", target_id="art_1",
            target_digest="sha256:artifact", approvals=approvals,
        )
        self.assertTrue(result["allowed"])
        self.assertTrue(result["approval_used"])
        self.assertEqual(approvals.calls[0][0], "appr_1")
        self.assertEqual(approvals.calls[0][1]["action"], "artifact.promote")

    def test_invalid_approval_returns_structured_denial(self):
        approvals = _Approvals(error_code="approval_expired")
        result = authorize_gateway_action(
            stage="code", tool_id="tool_contract.release",
            workspace_id="ws_1", approval_id="appr_old",
            action="tool.release.approve", approvals=approvals,
        )
        self.assertFalse(result["allowed"])
        self.assertTrue(result["requires_human"])
        self.assertEqual(result["reason"], "approval_expired")


if __name__ == "__main__":
    unittest.main()
