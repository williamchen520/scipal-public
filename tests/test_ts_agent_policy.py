"""TS Agent capability policy tests."""
from __future__ import annotations

import unittest

from services.agents.ts_agent_policy import (
    allowed_tool_levels,
    allowed_tools,
    authorize_tool_call,
)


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


if __name__ == "__main__":
    unittest.main()
