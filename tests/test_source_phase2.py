"""Phase 2 PubMed/Crossref adapters and dedupe."""

import unittest

from services.sources.crossref_json import CrossrefJSONAdapter
from services.sources.dedupe import choose_primary, group_by_work
from services.sources.pubmed_xml import PubMedXMLAdapter
from services.sources.records import RawDocument, SourceRecord
from services.sources.registry import ADAPTERS

PUBMED = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>12345</PMID><Article>
<ArticleTitle>Diabetic panvascular disease: a review</ArticleTitle>
<Abstract><AbstractText>DPD is a systemic vascular syndrome.</AbstractText></Abstract>
<AuthorList><Author><ForeName>A</ForeName><LastName>Smith</LastName></Author></AuthorList>
<Journal><Title>Journal of Diabetes</Title><JournalIssue><PubDate><Year>2025</Year></PubDate></JournalIssue></Journal>
<ELocationID EIdType="doi">10.1000/xyz</ELocationID>
</Article></MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType="doi">10.1000/xyz</ArticleId></ArticleIdList>
<PublicationTypeList><PublicationType>Review</PublicationType></PublicationTypeList></PubmedData></PubmedArticle></PubmedArticleSet>"""

CROSSREF = b"""{"message":{"items":[{"DOI":"10.1000/xyz","title":["DPD review"],"abstract":"<jats:p>Crossref abstract</jats:p>","author":[{"given":"A","family":"Smith"}],"container-title":["Journal"],"type":"journal-article","issued":{"date-parts":[[2025]]}}]}}"""


class Phase2Test(unittest.TestCase):
    def test_registry(self) -> None:
        self.assertEqual(set(ADAPTERS), {"pmc", "pubmed", "crossref", "publisher", "pdf"})

    def test_pubmed(self) -> None:
        raw = RawDocument("pubmed", "12345", "application/xml", PUBMED, "pubmed-xml")
        record = PubMedXMLAdapter().parse(raw)
        self.assertEqual(record.pmid, "12345")
        self.assertEqual(record.doi, "10.1000/xyz")
        self.assertEqual(record.article_type, "review")
        self.assertEqual(record.full_text_level, "abstract")

    def test_crossref(self) -> None:
        raw = RawDocument("crossref", "10.1000/xyz", "application/json", CROSSREF, "crossref-json")
        record = CrossrefJSONAdapter().parse(raw)
        self.assertEqual(record.doi, "10.1000/xyz")
        self.assertEqual(record.article_type, "research")
        self.assertIn("Crossref abstract", record.abstract)

    def test_dedupe_primary(self) -> None:
        pmc = SourceRecord("pmc", "PMC1", "jats", "t", doi="10.1000/xyz", full_text_level="full_text", raw_hash="a")
        pubmed = SourceRecord("pubmed", "12345", "pubmed-xml", "t", doi="10.1000/xyz", full_text_level="abstract", raw_hash="b")
        crossref = SourceRecord("crossref", "10.1000/xyz", "crossref-json", "t", doi="10.1000/xyz", full_text_level="metadata_only", raw_hash="c")
        groups = group_by_work([crossref, pubmed, pmc])
        self.assertEqual(len(groups), 1)
        self.assertIs(choose_primary(groups[0]), pmc)


if __name__ == "__main__":
    unittest.main()
