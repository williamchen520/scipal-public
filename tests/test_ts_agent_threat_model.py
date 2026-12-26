"""T3.6 TS Agent threat-model negative tests."""
from __future__ import annotations

import os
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
from services.security.principal import Principal
from services.security.permission_dimensions import (
    DimensionClaim,
    PermissionDimensionError,
    authorize_actor_dimensions,
    authorize_dimensions,
    resolve_dimensions,
)
from services.security.threat_model import (
    ASSETS,
    OWASP_LLM,
    STRIDE,
    Threat,
    ThreatModelError,
    coverage,
    default_threats,
    render_markdown,
    report,
    validate_threats,
)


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

    def test_grant_requires_principal_in_auth_required_mode(self):
        token = issue_gateway_grant(
            workspace_id="ws_1", task_id="task_1", context_digest="sha256:ctx",
            stage="code", allowed_tools_for_grant=["code.search"],
            secret="test-key",
        )
        grant = verify_gateway_grant(token, secret="test-key")
        agent = Principal(user_id="agent_1", workspace_id="ws_1", kind="agent")
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False):
            denied = authorize_grant_tool(grant, "code.search")
            allowed = authorize_grant_tool(grant, "code.search", principal=agent)
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["reason"], "principal_required")
        self.assertTrue(allowed["allowed"])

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

    def test_dimension_deny_overrides_allow_and_missing_defaults_deny(self):
        claims = [
            DimensionClaim("data_access", "allow", "role_allow", "approved"),
            DimensionClaim("data_access", "deny", "object_acl_deny", "none"),
        ]
        resolved = resolve_dimensions(claims)
        self.assertFalse(resolved["data_access"]["allowed"])
        self.assertEqual(resolved["data_access"]["source"], "object_acl_deny")
        self.assertTrue(resolved["data_access"]["conflict"])
        self.assertFalse(resolved["network"]["allowed"])
        self.assertEqual(resolved["network"]["source"], "default_deny")

    def test_required_dimensions_require_base_authorization(self):
        all_allow = [
            DimensionClaim(dimension, "allow", "role_allow")
            for dimension in ("data_access", "compute", "network", "file_write")
        ]
        decision = authorize_dimensions(
            all_allow, required=("data_access", "compute", "network", "file_write"),
        )
        self.assertTrue(decision["allowed"])
        base_denied = authorize_dimensions(all_allow, base_allowed=False)
        self.assertFalse(base_denied["allowed"])
        self.assertEqual(base_denied["reason"], "base_authorization_denied")
        with self.assertRaises(PermissionDimensionError):
            DimensionClaim("unknown_dimension", "allow", "role_allow")

    def test_actor_dimension_composition_cannot_escalate_human_only_action(self):
        all_allow = [
            DimensionClaim(dimension, "allow", "role_allow")
            for dimension in ("data_access", "compute", "network", "file_write")
        ]
        agent = authorize_actor_dimensions(
            Principal(user_id="agent", kind="agent"), "approve", all_allow,
        )
        self.assertFalse(agent["allowed"])
        self.assertEqual(agent["reason"], "base_authorization_denied")
        human = authorize_actor_dimensions(
            Principal(user_id="alice", kind="user"), "approve", all_allow,
        )
        self.assertTrue(human["allowed"])


class SecurityThreatModelTests(unittest.TestCase):
    def test_default_model_covers_stride_owasp_assets_and_owners(self):
        model = default_threats()
        data = report(model)
        self.assertGreaterEqual(data["total"], 10)
        self.assertEqual(data["missing_stride"], [])
        self.assertEqual(data["missing_owasp"], [])
        self.assertEqual(data["errors"], [])
        self.assertEqual(set(data["coverage"]["assets"]), set(ASSETS))
        self.assertEqual(set(data["coverage"]["stride"]), set(STRIDE))
        self.assertEqual(set(data["coverage"]["owasp"]), set(OWASP_LLM))
        for threat in model:
            self.assertTrue(threat.owner)
            self.assertTrue(threat.mitigation)
            self.assertTrue(threat.verification)
        self.assertTrue(data["high_risk"])

    def test_markdown_contains_controls_and_all_threat_ids(self):
        text = render_markdown()
        self.assertIn("# STRIDE / OWASP LLM Threat Model (E14)", text)
        for threat in default_threats():
            self.assertIn(threat.threat_id, text)
        self.assertIn("tests.test_ts_agent_provider", text)

    def test_open_high_risk_and_duplicate_ids_are_rejected_by_validation(self):
        first = default_threats()[0]
        open_high = Threat(
            **{**first.as_dict(), "status": "open"},
        )
        errors = validate_threats([first, first, open_high])
        self.assertTrue(any("duplicate" in error for error in errors))
        self.assertTrue(any("open" in error for error in errors))
        with self.assertRaises(ThreatModelError):
            Threat(
                threat_id="bad", title="bad", stride="unknown", owasp="LLM01",
                assets=("user_data",), severity="low", owner="o", mitigation="m",
                verification="v",
            )


if __name__ == "__main__":
    unittest.main()
