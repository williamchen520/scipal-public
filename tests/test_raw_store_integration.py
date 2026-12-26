"""Optional integration test for immutable raw store + provenance."""

import os
import unittest
from tests.support.env_gate import env_gated
from pathlib import Path

from services.sources.pmc_jats import PMCJatsAdapter
from services.sources.raw_store import RawStore

SAMPLE = Path("documents_xml/PMC10360191.xml")
DSN = os.environ.get("SCIPAL_PG_OWNER_DSN", "")


class RawStoreIntegrationTest(unittest.TestCase):
    @env_gated(DSN and SAMPLE.exists(), "PG DSN or sample JATS missing")
    def test_save_is_idempotent_and_links(self) -> None:
        import psycopg

        raw, record = PMCJatsAdapter().load_file(SAMPLE)
        with psycopg.connect(DSN) as conn:
            store = RawStore(conn=conn)
            first = store.save(raw)
            second = store.save(raw)
            self.assertEqual(first, second)
            store.link_paper(paper_id="paper_PMC10360191", raw=raw, record=record)
            row = conn.execute(
                "SELECT source_kind, content_hash, parser_version FROM paper_sources WHERE source_id=%s",
                (raw.source_key,),
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row[0], "jats")
            self.assertEqual(row[1], raw.raw_hash)
            conn.rollback()


if __name__ == "__main__":
    unittest.main()
