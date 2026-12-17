"""P0.13 control-plane reuse checks."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.control_plane_reuse_check import CANONICAL, check


class ControlPlaneReuseTest(unittest.TestCase):
    def test_canonical_control_plane_modules_exist(self):
        report = check()
        self.assertTrue(report["ok"], report)
        for group in (
            "queue", "gateway", "ledger", "audit", "hitl", "bio_run", "scheduler",
        ):
            self.assertIn(group, CANONICAL)

    def test_reuse_document_bounds_are_present(self):
        text = Path("docs/ops/Control-Plane-Reuse.md").read_text(encoding="utf-8")
        for term in (
            "不新增第二套", "rag_control", "agent_tasks", "scheduler",
            "HITL", "BioRun", "audit",
        ):
            self.assertIn(term, text)


if __name__ == "__main__":
    unittest.main()
