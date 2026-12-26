"""ETH-02: JATS permissions become structured license fields."""

import unittest
from pathlib import Path

from build_db.jats_parser import parse_jats


class JatsPermissionsTest(unittest.TestCase):
    def test_cc_by_is_extracted(self) -> None:
        xml = Path("tests/fixtures/jats_cc_by.xml").read_text(encoding="utf-8")
        meta = parse_jats(xml)["metadata"]
        self.assertEqual(meta["license"], "CC BY")
        self.assertEqual(meta["license_source"], "jats-permissions")
        self.assertIn("creativecommons.org/licenses/by/4.0", meta["license_url"])
        self.assertIn("2026", meta["copyright_statement"])

    def test_missing_permissions_is_empty_not_guessed(self) -> None:
        xml = "<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front></article>"
        meta = parse_jats(xml)["metadata"]
        self.assertEqual(meta["license"], "")
        self.assertEqual(meta["license_source"], "")


if __name__ == "__main__":
    unittest.main()
