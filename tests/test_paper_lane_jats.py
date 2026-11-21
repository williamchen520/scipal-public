"""P2.1 JATS metadata extraction."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.imports.paper_lane import parse_jats

SAMPLE = """<?xml version="1.0"?>
<article article-type="research-article">
  <front>
    <journal-meta><journal-title>Test Journal</journal-title></journal-meta>
    <article-meta>
      <title-group><article-title>JATS metadata test</article-title></title-group>
      <article-id pub-id-type="doi">10.1234/test.2</article-id>
      <pub-date><year>2025</year></pub-date>
      <abstract><p>This is a sufficiently long abstract for the parser.</p></abstract>
    </article-meta>
  </front>
  <body><sec><title>Methods</title><p>Methods text.</p></sec></body>
</article>
"""


class JatsMetadataTests(unittest.TestCase):
    def test_doi_year_abstract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.xml"
            path.write_text(SAMPLE, encoding="utf-8")
            data = parse_jats(path)
        self.assertEqual(data["doi"], "10.1234/test.2")
        self.assertEqual(data["year"], "2025")
        self.assertIn("sufficiently long abstract", data["abstract"])
        self.assertEqual(data["title"], "JATS metadata test")
        self.assertEqual(len(data["content_hash"]), 64)


if __name__ == "__main__":
    unittest.main()
