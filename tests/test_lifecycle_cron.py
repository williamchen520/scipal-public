"""Cron entrypoints for retention/retraction lifecycle."""

import unittest
from unittest import mock

from scripts import check_retractions


class RetractionCronTest(unittest.TestCase):
    def test_flags_candidates(self) -> None:
        with mock.patch.object(check_retractions, "candidates", return_value=[{"paper_id": "p1", "doi": "10.1/x"}]), \
             mock.patch.object(check_retractions, "check_doi", return_value=[{"flag_type": "retracted", "source": "openalex"}]), \
             mock.patch.object(check_retractions, "flag_paper") as flag, \
             mock.patch.object(check_retractions.sqlite3, "connect"):
            with mock.patch("sys.argv", ["check_retractions.py", "--limit", "5"]):
                self.assertEqual(check_retractions.main(), 0)
        flag.assert_called_once()


if __name__ == "__main__":
    unittest.main()
