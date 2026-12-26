"""Phase 3 HTML/PDF adapters and evidence gate."""

import os
import unittest
from tests.support.env_gate import env_gated

from services.sources.gate import evaluate, evaluate_watch, is_license_allowed
from services.sources.html_schema import PublisherHTMLAdapter
from services.sources.pdf_adapter import PDFAdapter
from services.sources.quarantine import QuarantineStore
from services.sources.records import RawDocument, SourceRecord

HTML = ("<html><head>"
        "<script type='application/ld+json'>"
        "{\"@type\":\"ScholarlyArticle\",\"headline\":\"HTML Paper\","
        "\"identifier\":\"10.1000/html\",\"license\":\"https://creativecommons.org/licenses/by/4.0/\","
        "\"author\":[{\"name\":\"A Smith\"}],\"isPartOf\":{\"name\":\"Journal\"},"
        "\"datePublished\":\"2025-01-01\"}"
        "</script><link rel='license' href='https://creativecommons.org/licenses/by/4.0/'/></head>"
        "<body><article><p>" + ("full text " * 120) + "</p></article></body></html>").encode()


def record(**kwargs):
    data = dict(
        source="pdf", source_id="paper.pdf", source_schema="pdf", title="T",
        full_text_level="full_text", license="CC BY 4.0", raw_hash="h",
    )
    data.update(kwargs)
    return SourceRecord(**data)


class Phase3Test(unittest.TestCase):
    def test_html(self) -> None:
        raw = RawDocument("publisher", "https://example.org/a", "text/html", HTML, "html")
        parsed = PublisherHTMLAdapter().parse(raw)
        self.assertEqual(parsed.doi, "10.1000/html")
        self.assertEqual(parsed.title, "HTML Paper")
        self.assertEqual(parsed.full_text_level, "full_text")

    def test_pdf(self) -> None:
        import fitz

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), "PDF Paper")
        for index in range(30):
            page.insert_text((72, 90 + index * 14), f"line {index} body text for PDF extraction")
        payload = doc.tobytes()
        doc.close()
        parsed = PDFAdapter().parse(RawDocument("pdf", "paper.pdf", "application/pdf", payload, "pdf"))
        self.assertEqual(parsed.full_text_level, "full_text")
        self.assertIn("PDF Paper", parsed.title)

    def test_gate(self) -> None:
        self.assertEqual(evaluate(record()).decision, "accept")
        self.assertEqual(evaluate(record(license="")).decision, "quarantine")
        self.assertEqual(evaluate(record(license="CC BY-NC 4.0")).decision, "quarantine")
        self.assertEqual(evaluate(record(retracted=True)).decision, "quarantine")
        self.assertEqual(evaluate(record(article_type="editorial")).decision, "quarantine")
        self.assertFalse(is_license_allowed("CC BY-ND 4.0"))
        self.assertEqual(
            evaluate_watch(record(article_type="case_report")).decision,
            "accept_low",
        )
        self.assertEqual(
            evaluate_watch(record(article_type="editorial")).decision,
            "quarantine",
        )

    @env_gated(os.environ.get("SCIPAL_PG_OWNER_DSN"), "PG DSN missing")
    def test_quarantine_store(self) -> None:
        import psycopg

        record_obj = record(license="")
        with psycopg.connect(os.environ["SCIPAL_PG_OWNER_DSN"]) as conn:
            QuarantineStore(conn=conn).add(record_obj, evaluate(record_obj))
            row = conn.execute(
                "SELECT reasons FROM source_quarantine WHERE source=%s AND source_id=%s",
                (record_obj.source, record_obj.source_id),
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertIn("license_missing", row[0])
            conn.rollback()
