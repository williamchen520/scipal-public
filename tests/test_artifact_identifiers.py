import unittest
from unittest.mock import patch

from services.artifacts.identifiers import artifact_doi


class ArtifactIdentifiersTest(unittest.TestCase):
    def test_returns_published_doi(self):
        with patch(
            "services.artifacts.identifiers.list_events",
            return_value=[
                {"action": "doi_reserved", "note": "{\"doi\":\"10.1/reserved\",\"status\":\"reserved\"}"},
                {"action": "doi_published", "note": "{\"doi\":\"10.1/published\",\"status\":\"published\",\"deposit_id\":7}"},
            ],
        ):
            doi = artifact_doi("art_test")
        self.assertEqual(doi["doi"], "10.1/published")
        self.assertEqual(doi["doi_url"], "https://doi.org/10.1/published")
        self.assertEqual(doi["status"], "published")

    def test_returns_empty_without_events(self):
        with patch("services.artifacts.identifiers.list_events", return_value=[]):
            self.assertEqual(artifact_doi("art_test"), {})


if __name__ == "__main__":
    unittest.main()
