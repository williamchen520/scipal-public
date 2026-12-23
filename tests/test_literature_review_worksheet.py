"""Current-corpus literature review worksheet tests."""
from __future__ import annotations

import unittest

from scripts.build_literature_review_worksheet import build_worksheet


class LiteratureReviewWorksheetTests(unittest.TestCase):
    def test_worksheet_keeps_review_fields_blank(self):
        worksheet, summary = build_worksheet()
        self.assertEqual(summary["rows"], 80)
        self.assertEqual(summary["review_status"]["needs_review"], 66)
        self.assertEqual(summary["review_status"]["needs_confirmation"], 14)
        self.assertEqual(summary["multi_hop"], 1)
        self.assertEqual(summary["human_reviewed"], 0)
        self.assertTrue(all(row["review_decision"] == "" for row in worksheet))
        self.assertTrue(all(row["review_status"] != "reviewed" for row in worksheet))


if __name__ == "__main__":
    unittest.main()
