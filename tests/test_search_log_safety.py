"""5A-2c: search logging must not default to verbose or raw queries."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SearchLogSafetyTests(unittest.TestCase):
    def test_verbose_defaults_false(self) -> None:
        for name in (
            "services/search/hybrid_retriever.py",
            "services/search/online_downloader.py",
            "scripts/data_collection/download_pmc_xml.py",
            "scripts/data_collection/download_protocols.py",
        ):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("verbose: bool = True", text, name)
        online = (ROOT / "services/search/online_search.py").read_text(encoding="utf-8")
        self.assertIn("verbose: bool = False", online)

    def test_online_query_is_hashed_not_raw(self) -> None:
        text = (ROOT / "services/search/online_search.py").read_text(encoding="utf-8")
        self.assertIn("hashlib.sha256(query.encode())", text)
        self.assertNotIn("PubMed: {query}", text)
        self.assertNotIn("PMC: {query}", text)
        protocols = (ROOT / "services/search/protocols_io_client.py").read_text(encoding="utf-8")
        self.assertIn("Protocols.io search: len=", protocols)
        self.assertNotIn("Protocols.io 搜索: '{query}'", protocols)


if __name__ == "__main__":
    unittest.main()
