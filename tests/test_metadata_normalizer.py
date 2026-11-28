"""S1 metadata normalization tests."""

from __future__ import annotations

import unittest

from services.metadata.normalizer import normalize_authors, normalize_doi, normalize_metadata, normalize_year


class MetadataNormalizerTests(unittest.TestCase):
    def test_doi_prefix_and_case(self) -> None:
        self.assertEqual(normalize_doi("https://doi.org/10.1000/ABC."), "10.1000/abc")
        self.assertEqual(normalize_doi("doi: 10.1000/X"), "10.1000/x")

    def test_authors_dedupe_and_order(self) -> None:
        self.assertEqual(
            normalize_authors(["Alice", "Bob", "alice"]),
            "Alice; Bob",
        )
        self.assertEqual(normalize_authors("Alice;  Bob ; Alice"), "Alice; Bob")

    def test_year(self) -> None:
        self.assertEqual(normalize_year("Published 2025-06"), 2025)
        self.assertIsNone(normalize_year("n.d."))

    def test_metadata_errors_and_warnings(self) -> None:
        result = normalize_metadata(
            {
                "title": "A paper",
                "doi": "10.1000/ok",
                "journal": "J",
                "year": 2025,
                "authors": ["A"],
            }
        )
        self.assertEqual(result["doi"], "10.1000/ok")
        self.assertEqual(result["metadata_errors"], [])
        self.assertEqual(result["metadata_warnings"], [])

    def test_bad_doi_is_error(self) -> None:
        result = normalize_metadata({"title": "A", "doi": "not-a-doi"})
        self.assertTrue(any("malformed DOI" in item for item in result["metadata_errors"]))


if __name__ == "__main__":
    unittest.main()
