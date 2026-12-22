"""TS Agent gateway grant tests."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from services.agents.ts_agent_grant import (
    GrantError,
    authorize_grant_tool,
    issue_gateway_grant,
    verify_gateway_grant,
)

SECRET = "test-gateway-key"


class TsAgentGrantTests(unittest.TestCase):
    def _grant(self, **overrides):
        values = {
            "workspace_id": "ws_1", "task_id": "task_1", "run_id": "run_1",
            "context_digest": "sha256:ctx", "stage": "code",
            "allowed_tools_for_grant": ["code.search", "workspace.write"],
            "ttl_seconds": 60, "now": 1000, "secret": SECRET,
        }
        values.update(overrides)
        return issue_gateway_grant(**values)

    def test_issue_verify_and_tool_scope(self):
        token = self._grant()
        grant = verify_gateway_grant(token, now=1001, secret=SECRET)
        self.assertEqual(grant["context_digest"], "sha256:ctx")
        self.assertEqual(grant["stage"], "code")
        self.assertTrue(authorize_grant_tool(grant, "code.search")["allowed"])
        denied = authorize_grant_tool(grant, "approval.write")
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["reason"], "authority_level_forbidden")

    def test_expired_and_tampered_grants_are_rejected(self):
        token = self._grant(ttl_seconds=1)
        with self.assertRaises(GrantError) as ctx:
            verify_gateway_grant(token, now=1002, secret=SECRET)
        self.assertEqual(ctx.exception.code, "grant_expired")
        with self.assertRaises(GrantError):
            verify_gateway_grant(token + "x", now=1000, secret=SECRET)
        with self.assertRaises(GrantError):
            verify_gateway_grant(token, now=1000, secret="wrong-key")

    def test_grant_tool_must_be_in_grant_allowlist(self):
        token = self._grant(allowed_tools_for_grant=["code.search"])
        grant = verify_gateway_grant(token, now=1000, secret=SECRET)
        decision = authorize_grant_tool(grant, "workspace.write")
        self.assertFalse(decision["allowed"])
        self.assertEqual(decision["reason"], "not_in_grant_allowlist")

    def test_missing_key_is_an_error(self):
        with mock.patch.dict(os.environ, {"SCIPAL_TS_AGENT_GATEWAY_KEY": ""}):
            with self.assertRaises(GrantError) as ctx:
                issue_gateway_grant(
                    workspace_id="ws_1", task_id="task_1",
                    context_digest="sha256:ctx", stage="code",
                )
            self.assertEqual(ctx.exception.code, "gateway_key_missing")


if __name__ == "__main__":
    unittest.main()
