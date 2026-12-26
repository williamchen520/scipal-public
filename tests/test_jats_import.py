"""JATS parser tests (no network)."""

from __future__ import annotations

import unittest

from build_db.jats_parser import parse_jats

SAMPLE = """<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink">
  <front>
    <article-meta>
      <title-group><article-title>A test article</article-title></title-group>
      <article-id pub-id-type="doi">10.1234/test.1</article-id>
      <pub-date><year>2026</year></pub-date>
      <abstract><p>Abstract text.</p></abstract>
    </article-meta>
    <journal-meta><journal-title>Test Journal</journal-title></journal-meta>
  </front>
  <body>
    <sec id="s1"><title>Introduction</title>
      <p>Intro text with a citation <xref ref-type="bibr" rid="R1">[1]</xref>.</p>
      <sec id="s1-1"><title>Background</title>
        <p>Nested paragraph with a figure <xref ref-type="fig" rid="F1">Fig 1</xref>.</p>
      </sec>
    </sec>
    <sec id="s2"><title>Methods</title>
      <p>Methods text.</p>
    </sec>
  </body>
  <floats-group>
    <fig id="F1"><label>Fig 1</label><caption>Figure caption.</caption></fig>
    <table-wrap id="T1"><label>Table 1</label><caption>Table caption.</caption></table-wrap>
  </floats-group>
  <back>
    <ref-list>
      <ref id="R1"><mixed-citation>Smith J. A paper. 2020. doi:10.9999/x</mixed-citation></ref>
    </ref-list>
  </back>
</article>
"""


class JatsTests(unittest.TestCase):
    def test_parser_structure(self) -> None:
        data = parse_jats(SAMPLE)
        self.assertEqual(data["metadata"]["title"], "A test article")
        self.assertEqual(data["metadata"]["doi"], "10.1234/test.1")
        self.assertEqual(len(data["sections"]), 3)
        nested = [s for s in data["sections"] if s["level"] == 2][0]
        self.assertEqual(nested["title"], "Background")
        self.assertTrue(nested["parent_id"])
        refs = data["references"]
        self.assertEqual(refs[0]["id"], "R1")
        self.assertEqual(refs[0]["doi"], "10.9999/x")
        xrefs = [x for p in data["paragraphs"] for x in p["xrefs"]]
        self.assertEqual({x["ref_type"] for x in xrefs}, {"bibr", "fig"})

class JatsDoiParenthesesTest(unittest.TestCase):
    def test_parentheses_doi_is_not_truncated(self):
        xml = '''<article><body><ref-list><ref id="R1"><mixed-citation>Mol Cell 2002. 10.1016/S1097-2765(02)00470-7</mixed-citation></ref></ref-list></body></article>'''
        self.assertEqual(parse_jats(xml)["references"][0]["doi"], "10.1016/s1097-2765(02)00470-7")


if __name__ == "__main__":
    unittest.main()
