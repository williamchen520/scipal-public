"""ETH-08: PMC OA links and Unpaywall whitelist."""

import unittest

from build_db.pmc_oa import commercial_use_allowed, parse_oa_links, unpaywall_allowed


class PmcOaTest(unittest.TestCase):
    def test_parse_links(self) -> None:
        xml = '<oa><records><record id="PMC1"><link format="tgz" href="https://s3/x.tar.gz"/></record></records></oa>'
        self.assertEqual(parse_oa_links(xml), ["https://s3/x.tar.gz"])

    def test_commercial_whitelist(self) -> None:
        self.assertTrue(commercial_use_allowed("CC BY 4.0"))
        self.assertTrue(commercial_use_allowed("CC0"))
        self.assertFalse(commercial_use_allowed("CC BY-NC"))

    def test_unpaywall_requires_oa_and_license(self) -> None:
        self.assertTrue(unpaywall_allowed({"is_oa": True, "best_oa_location": {"license": "cc by"}}))
        self.assertFalse(unpaywall_allowed({"is_oa": True, "best_oa_location": {"license": "cc by-nc"}}))
        self.assertFalse(unpaywall_allowed({"is_oa": False}))


if __name__ == "__main__":
    unittest.main()
