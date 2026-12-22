"""T3.6 TS Agent threat-model negative tests."""
from __future__ import annotations

import tempfile
import unittest
from unittest import mock

from services.agents.ts_agent_grant import (
    GrantError,
    authorize_grant_tool,
    issue_gateway_grant,
    verify_gateway_grant,
)
from services.agents.ts_agent_human_gate import authorize_gateway_action
from services.agents.ts_agent_policy import authorize_tool_call
from services.agents.ts_agent_sandbox import build_sandbox_spec, docker_run_args
from services.agents.ts_agent_session_policy import (
    SessionPolicyError,
    authorize_extension,
    redact_session_payload,
    session_retention_hours,
)
from services.governance.approvals import ApprovalError
from services.runtime.bio_context import ContextPackError, build_context_pack
from services.runtime.ts_agent_context import build_context_anchor, validate_context_anchor
from services.runtime.ts_agent_rehandoff import RehandoffError, rehandoff_from_snapshot
from services.runtime.ts_agent_snapshot import snapshot_ttl_days


class _FakeApprovals:
    def __init__(self, error_code=""):
        self.error_code = error_code
        self.calls = 0

    def use(self, approval_id, **kwargs):
        self.calls += 1
        if self.error_code:
            raise ApprovalError("denied", self.error_code)
        return object()


def _anchor():
    pack = build_context_pack(
        workspace_id="ws_1", case_id="case_1", task_id="task_1",
        run_id="run_1", stage="code", policy_version="v1",
        data_class="public", token_budget=1000, evidence_refs=["ev_1"],
        nodes=[{"node_id": "case:case_1", "layer": "semantic",
                "type": "case_context", "label": "case_1"}],
    )
    return pack, build_context_anchor(pack)


class TsAgentThreatModelTests(unittest.TestCase):
    def test_grant_cannot_unlock_authority_tools(self):
        token = issue_gateway_grant(
            workspace_id="ws_1", task_id="task_1", context_digest="sha256:ctx",
            stage="code", allowed_tools_for_grant=["tool_contract.release"],
            secret="test-key",
        )
        grant = verify_gateway_grant(token, secret="test-key")
        decision = authorize_grant_tool(grant, "tool_contract.release")
        self.assertFalse(decision["allowed"])
        self.assertEqual(decision["reason"], "authority_level_forbidden")

    def test_human_gate_denies_missing_and_invalid_approval(self):
        missing = authorize_gateway_action(
            stage="code", tool_id="artifact.promote", workspace_id="ws_1",
            approvals=_FakeApprovals(),
        )
        self.assertFalse(missing["allowed"])
        self.assertTrue(missing["requires_human"])
        invalid = authorize_gateway_action(
            stage="code", tool_id="artifact.promote", workspace_id="ws_1",
            approval_id="appr_1", approvals=_FakeApprovals("approval_expired"),
        )
        self.assertFalse(invalid["allowed"])
        self.assertEqual(invalid["reason"], "approval_expired")

    def test_sandbox_profile_cannot_be_privileged(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = build_sandbox_spec(workspace_path=tmp)
            args = docker_run_args(spec)
        self.assertEqual(spec["network"], "none")
        self.assertTrue(spec["read_only_root"])
        self.assertNotIn("--privileged", args)
        self.assertNotIn("/var/run/docker.sock", " ".join(args))

    def test_runtime_session_and_snapshot_reject_raw_data(self):
        self.assertNotIn("raw", redact_session_payload({"raw": "x", "safe": "y"}))
        with self.assertRaises(SessionPolicyError):
            session_retention_hours("raw")
        with self.assertRaises(Exception):
            snapshot_ttl_days("raw")

    def test_third_party_extension_is_denied(self):
        decision = authorize_extension(
            "third-party", "1.0.0", first_party=False,
            allowlist={"third-party": ("1.0.0",)},
        )
        self.assertFalse(decision["allowed"])
        self.assertEqual(decision["reason"], "third_party_extension_forbidden")

    def test_anchor_tamper_and_unknown_tool_are_denied(self):
        _, anchor = _anchor()
        anchor["evidence_refs"] = ["ev_tampered"]
        self.assertTrue(any("anchor_digest" in error
                            for error in validate_context_anchor(anchor)))
        self.assertFalse(authorize_tool_call("code", "db.raw_read")["allowed"])

    def test_expired_snapshot_cannot_rehandoff(self):
        with mock.patch(
            "services.runtime.ts_agent_rehandoff.get_snapshot",
            return_value=None,
        ), self.assertRaises(RehandoffError):
            rehandoff_from_snapshot("ctxsnap_missing", provider="ts_agent")


if __name__ == "__main__":
    unittest.main()
