"""S2 re-anchor helpers."""

from __future__ import annotations

import unittest

from services.evidence.reanchor import normalize_quote, paper_root


class ReanchorTests(unittest.TestCase):
    def test_normalize_quote(self) -> None:
        self.assertEqual(normalize_quote("A  B\nC"), "a b c")

    def test_paper_root(self) -> None:
        self.assertEqual(paper_root("paper_PMC13616637_ab84d6de_xml"), "paper_PMC13616637")
        self.assertEqual(paper_root("paper_PMC13616637"), "paper_PMC13616637")


if __name__ == "__main__":
    unittest.main()
