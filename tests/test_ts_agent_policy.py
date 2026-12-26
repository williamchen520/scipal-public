"""TS Agent capability policy tests."""
from __future__ import annotations

import unittest

from services.agents.ts_agent_policy import (
    allowed_tool_levels,
    allowed_tools,
    authorize_tool_call,
)
from services.security.agent_authorization import authorize_actor_action
from services.security.principal import Principal


class TsAgentPolicyTests(unittest.TestCase):
    def test_code_stage_is_the_only_stage_with_workspace_and_sandbox(self):
        code_tools = set(allowed_tools("code"))
        self.assertIn("workspace.write", code_tools)
        self.assertIn("sandbox.exec", code_tools)
        self.assertEqual(allowed_tool_levels("code"), ["L0", "L1", "L2"])
        for stage in ("plan", "qc", "run", "interpret", "review"):
            tools = set(allowed_tools(stage))
            self.assertNotIn("workspace.write", tools)
            self.assertNotIn("sandbox.exec", tools)
            self.assertEqual(allowed_tool_levels(stage), ["L0"])

    def test_authority_tools_are_always_forbidden(self):
        for stage in ("plan", "code", "review"):
            decision = authorize_tool_call(stage, "tool_contract.release")
            self.assertFalse(decision["allowed"])
            self.assertEqual(decision["reason"], "authority_level_forbidden")
            self.assertEqual(decision["level"], "L4")

    def test_unknown_tool_and_stage_are_denied(self):
        self.assertFalse(authorize_tool_call("code", "unknown.tool")["allowed"])
        self.assertFalse(authorize_tool_call("unknown", "code.search")["allowed"])
        self.assertFalse(authorize_tool_call("plan", "workspace.write")["allowed"])


class AgentAuthorizationTests(unittest.TestCase):
    def test_agent_cannot_perform_human_only_actions(self):
        agent = Principal(user_id="agent_1", workspace_id="ws_1", kind="agent")
        human = Principal(user_id="human_1", workspace_id="ws_1", kind="user")
        for action in ("tool.release.approve", "tool_contract.release", "publish", "manage_members"):
            denied = authorize_actor_action(agent, action)
            self.assertFalse(denied["allowed"], action)
            self.assertEqual(denied["reason"], "human_only_action")
        self.assertTrue(authorize_actor_action(human, "tool.release.approve")["allowed"])

    def test_agent_allowed_reads_but_unknown_actions_are_denied(self):
        agent = Principal(user_id="agent_1", workspace_id="ws_1", kind="agent")
        self.assertTrue(authorize_actor_action(agent, "read")["allowed"])
        self.assertTrue(authorize_actor_action(agent, "code.search")["allowed"])
        self.assertFalse(authorize_actor_action(agent, "unknown.action")["allowed"])

    def test_authority_tools_never_escalate_agent(self):
        agent = Principal(user_id="agent_1", workspace_id="ws_1", kind="agent")
        denied = authorize_actor_action(
            agent, "tool.call", stage="code", tool_id="tool_contract.release",
        )
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["reason"], "authority_level_forbidden")
        self.assertTrue(denied["requires_human"])
        allowed = authorize_actor_action(
            agent, "tool.call", stage="plan", tool_id="code.search",
        )
        self.assertTrue(allowed["allowed"])


if __name__ == "__main__":
    unittest.main()
