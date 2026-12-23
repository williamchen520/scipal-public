"""L2 end-to-end orchestration tests."""
from __future__ import annotations

import unittest
from unittest import mock

from scripts import run_literature_end_to_end as e2e


class LiteratureEndToEndTests(unittest.TestCase):
    def test_orchestrator_links_three_stages(self):
        with mock.patch.object(
            e2e.topic_module,
            "run_flow",
            return_value={"evidence": [{"paper_id": "p1"}], "evidence_count": 1},
        ), mock.patch.object(
            e2e.claim_module,
            "run_claim_stage",
            return_value={"claim_id": "c1", "evidence_count": 1},
        ), mock.patch.object(
            e2e.review_module,
            "run_review_stage",
            return_value={
                "artifact_id": "a1",
                "artifact_state": "draft",
                "artifact_scope": "working",
                "markdown": "# draft",
                "markdown_path": "",
            },
        ):
            report = e2e.run_end_to_end("topic", write_files=False)
        self.assertTrue(report["ok"])
        self.assertEqual(report["stage"], "end_to_end")
        self.assertEqual(report["claim"]["claim_id"], "c1")
        self.assertEqual(report["review"]["artifact_id"], "a1")


if __name__ == "__main__":
    unittest.main()
