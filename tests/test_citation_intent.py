"""Citation intent classifier."""

from __future__ import annotations

import unittest

from services.search.citation_intent import classify


class CitationIntentTests(unittest.TestCase):
    def test_classify(self) -> None:
        self.assertEqual(classify("However, this contradicts the trial."), "contrast")
        self.assertEqual(classify("This is consistent with prior work."), "support")
        self.assertEqual(classify("The study enrolled 120 patients."), "mention")

if __name__ == "__main__":
    unittest.main()
