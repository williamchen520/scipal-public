"""Watch bridge: Crossref base + PubMed discovery."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.watch import source_bridge


class WatchSourceBridgeTest(unittest.TestCase):
    def test_adds_pubmed_and_dedupes(self) -> None:
        base = [{"doi": "10.1/base", "title": "base", "published": "2026-01-01"}]
        items = [
            SimpleNamespace(record=SimpleNamespace(
                doi="10.1/base", title="dup", abstract="", journal="J",
                year="2026", authors="", source="pubmed",
            )),
            SimpleNamespace(record=SimpleNamespace(
                doi="10.1/new", title="new", abstract="a", journal="J",
                year="2026", authors="A", source="pubmed",
            )),
        ]
        with patch("services.watch.source_bridge.watch_discovery.crossref_candidates", return_value=base),              patch("services.watch.source_bridge.source_discovery.discover", return_value=items):
            out = source_bridge.candidates(["1234-5678"], "2026-01-01", "2026-12-31", query="q")
        self.assertEqual([c["doi"] for c in out], ["10.1/base", "10.1/new"])

    def test_filters_old_year(self) -> None:
        old = SimpleNamespace(record=SimpleNamespace(
            doi="10.1/old", title="old", abstract="", journal="J",
            year="2020", authors="", source="pubmed",
        ))
        with patch("services.watch.source_bridge.watch_discovery.crossref_candidates", return_value=[]),              patch("services.watch.source_bridge.source_discovery.discover", return_value=[old]):
            out = source_bridge.candidates([], "2026-01-01", "2026-12-31", query="q")
        self.assertEqual(out, [])


if __name__ == "__main__":
    unittest.main()
