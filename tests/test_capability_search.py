import unittest

from scripts.capability_search import build_report, search


class CapabilitySearchTest(unittest.TestCase):
    def test_finds_viewpoint_capability(self):
        matches = search("approved viewpoint outbox index")
        self.assertTrue(matches)
        self.assertIn("cap.proposals.viewpoint_index", [item["id"] for item in matches])

    def test_empty_query_returns_no_match(self):
        self.assertEqual(search("zzzz-not-a-capability"), [])

    def test_report_requires_human_review(self):
        report = build_report("viewpoint index", search("viewpoint index"))
        self.assertEqual(report["decision"], "review")
        self.assertFalse(report["human_confirmed"])


if __name__ == "__main__":
    unittest.main()
