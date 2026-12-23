"""L2.1 literature topic flow tests."""
from __future__ import annotations

import unittest

from scripts.run_literature_topic_flow import build_evidence, run_flow


class LiteratureTopicFlowTests(unittest.TestCase):
    def test_evidence_bundle_preserves_provenance(self):
        report = run_flow(
            "test topic",
            top_k=2,
            search=lambda query, top_k: {
                "results": [
                    {"paper_id": "p1", "para_id": "p1_para", "score": 0.8, "text": "evidence"},
                    {"paper_id": "p2", "para_id": "p2_para", "score": 0.7, "text": "evidence2"},
                ]
            },
        )
        self.assertEqual(report["stage"], "retrieval")
        self.assertEqual(report["evidence_count"], 2)
        self.assertEqual(report["evidence"][0]["paper_id"], "p1")
        self.assertEqual(report["evidence"][0]["para_id"], "p1_para")
        self.assertTrue(report["next"].startswith("claim/review/artifact"))

    def test_evidence_text_is_bounded(self):
        rows = build_evidence({"results": [{"paper_id": "p", "para_id": "para", "text": "x" * 50}]}, limit=10)
        self.assertTrue(rows[0]["text"].endswith("..."))
        self.assertLess(len(rows[0]["text"]), 20)


if __name__ == "__main__":
    unittest.main()
