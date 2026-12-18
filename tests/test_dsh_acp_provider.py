"""Optional DSH ACP provider tests."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from services.agents.bio_code import CodeAuthoringError, CodeAuthoringRequest
from services.agents.dsh_acp import DshAcpCodeAuthoringProvider

HITS = [{
    "unit_id": "u1",
    "symbol_name": "normalize",
    "path": "src/a.py",
    "start_line": 1,
    "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1",
    "package_version": "1.0",
}]


class DshAcpProviderTest(unittest.TestCase):
    def test_propose_over_acp_stdio(self):
        provider = DshAcpCodeAuthoringProvider(
            lambda query, top_k: HITS,
            command=[sys.executable, "-u", str(Path(__file__).with_name("support_acp_server.py"))],
        )
        proposal = provider.propose(CodeAuthoringRequest(
            task="add normalize wrapper", target_paths=("src/a.py",),
        ))
        self.assertEqual(proposal.provider, "dsh")
        self.assertEqual(proposal.files[0]["path"], "src/a.py")
        self.assertEqual(proposal.status, "proposed")

    def test_missing_command_is_disabled(self):
        with mock.patch.dict(os.environ, {"SCIPAL_DSH_ACP_COMMAND": ""}):
            provider = DshAcpCodeAuthoringProvider(
                lambda query, top_k: HITS, command=[],
            )
        with self.assertRaises(CodeAuthoringError) as ctx:
            provider.propose(CodeAuthoringRequest(task="add wrapper"))
        self.assertEqual(ctx.exception.code, "dsh_provider_not_configured")


if __name__ == "__main__":
    unittest.main()
