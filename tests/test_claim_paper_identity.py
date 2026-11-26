import unittest

from services.claims.service import canonical_paper_id


class ClaimPaperIdentityTest(unittest.TestCase):
    def test_versioned_pmc_alias_collapses(self):
        self.assertEqual(
            canonical_paper_id("paper_PMC13399579_937f5057_xml"),
            canonical_paper_id("paper_PMC13399579"),
        )

    def test_non_pmc_id_stays(self):
        self.assertEqual(canonical_paper_id("paper_watch_pmc13661018"), "paper_watch_pmc13661018")


if __name__ == "__main__":
    unittest.main()
