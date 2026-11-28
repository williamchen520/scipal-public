"""H2 MCP gateway contract tests: tools stay small, resources are templated."""
from __future__ import annotations

import asyncio
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp_server.harness_server import harness_health, mcp  # noqa: E402


class HarnessMCPTest(unittest.TestCase):
    def test_health(self):
        body = json.loads(harness_health())
        self.assertTrue(body["ok"])

    def test_tool_count_and_names(self):
        tools = asyncio.run(mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertLessEqual(len(names), 8)
        self.assertEqual(
            names,
            {
                "harness_health",
                "harness_list_trials",
                "harness_get_trial",
                "harness_submit_trial",
                "harness_get_run",
                "harness_cancel_run",
                "harness_get_trace",
                "harness_evaluate_run",
            },
        )

    def test_resource_templates(self):
        templates = asyncio.run(mcp.list_resource_templates())
        uris = {item.uri_template for item in templates}
        self.assertIn("harness://runs/{run_id}/trace", uris)
        self.assertIn("harness://trials/{trial_id}", uris)


if __name__ == "__main__":
    unittest.main()
