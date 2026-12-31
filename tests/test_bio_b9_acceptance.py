"""B9: deterministic bio stack acceptance scenarios."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.harness.bio_acceptance import pre_research_gate, run_scenarios


class BioB9AcceptanceTest(unittest.TestCase):
    def test_scenarios_pass(self):
        result = run_scenarios()
        self.assertTrue(result["ok"], result["checks"])
        ids = {item["id"] for item in result["checks"]}
        for required in ("site_locality", "no_raw_cross_site", "plan_hash",
                         "code_derivation_candidate", "tool_release_requires_approval",
                         "draft_rejected", "approved_runnable", "computed_evidence",
                         "bio_harness_assertions", "local_code_provider_default",
                         "local_code_proposal", "local_code_repair"):
            self.assertIn(required, ids)

    def test_b4_remains_preresearch(self):
        gate = pre_research_gate(Path("docs/plans/bio-agent/00-execution-plan.json"))
        self.assertTrue(gate["ok"])
        self.assertEqual(gate["status"], "pre_research")
        self.assertIn("instrument computer", gate["blocked_by"])


if __name__ == "__main__":
    unittest.main()
