"""Pi / TS Agent provider boundary tests."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from services.agents.bio_code import (
    CodeAuthoringError,
    CodeAuthoringRequest,
    build_code_authoring_provider,
)
from services.agents.ts_agent import TsAgentCodeAuthoringProvider
from services.runtime.bio_context import build_context_pack

HITS = [{
    "unit_id": "u1", "symbol_name": "normalize", "path": "src/a.py",
    "start_line": 1, "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1", "package_version": "1.0",
}]


def _pack():
    return build_context_pack(
        workspace_id="ws_1", case_id="case_1", stage="code",
        policy_version="bio-context-v0.1", data_class="public",
        token_budget=1000, nodes=[{
            "node_id": "case:case_1", "layer": "semantic",
            "type": "case_context", "label": "case_1",
        }],
    )


class TsAgentProviderTests(unittest.TestCase):
    def _provider(self):
        return TsAgentCodeAuthoringProvider(
            lambda query, top_k: HITS,
            command=[sys.executable, "-u",
                     str(Path(__file__).with_name("support_ts_agent_server.py"))],
        )

    def test_propose_over_json_stdio_with_context_pack(self):
        provider = self._provider()
        with mock.patch.dict(os.environ, {
            "SCIPAL_CORE_DSN": "postgresql://forbidden",
            "SCIPAL_HUMAN_ACTION_TOKEN": "forbidden",
        }):
            proposal = provider.propose(CodeAuthoringRequest(
                task="add normalize wrapper", target_paths=("src/a.py",),
                context_pack=_pack(),
            ))
        self.assertEqual(proposal.provider, "ts_agent")
        self.assertEqual(proposal.files[0]["path"], "src/a.py")
        self.assertEqual(proposal.status, "proposed")

    def test_missing_command_is_disabled(self):
        with mock.patch.dict(os.environ, {"SCIPAL_TS_AGENT_COMMAND": ""}):
            provider = TsAgentCodeAuthoringProvider(
                lambda query, top_k: HITS, command=[],
            )
        with self.assertRaises(CodeAuthoringError) as ctx:
            provider.propose(CodeAuthoringRequest(task="add wrapper"))
        self.assertEqual(ctx.exception.code, "ts_agent_not_configured")

    def test_factory_selects_ts_agent(self):
        provider = build_code_authoring_provider(
            lambda query, top_k: HITS,
            provider="ts_agent",
            ts_agent_command=[sys.executable, "-u",
                              str(Path(__file__).with_name("support_ts_agent_server.py"))],
        )
        self.assertIsInstance(provider, TsAgentCodeAuthoringProvider)


if __name__ == "__main__":
    unittest.main()
