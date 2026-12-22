"""ETH-04: retrieval carries license; license lines are not boilerplate."""

import sqlite3
import unittest

from services.search.boilerplate_filter import is_boilerplate_line
from services.search.hybrid_search import HybridSearch


class _Conn:
    def __init__(self, rows=None, error=False):
        self.rows = rows or []
        self.error = error

    def execute(self, sql, params=None):
        if self.error:
            raise sqlite3.OperationalError("no such column: license")
        return self

    def fetchall(self):
        return self.rows


class RetrievalLicenseTest(unittest.TestCase):
    def test_license_attached(self) -> None:
        svc = object.__new__(HybridSearch)
        svc.conn = _Conn([{"paper_id": "p1", "license": "CC BY"}])
        hits = [{"paper_id": "p1", "text": "x"}]
        out = HybridSearch._attach_licenses(svc, hits)
        self.assertEqual(out[0]["license"], "CC BY")

    def test_missing_license_column_does_not_fail(self) -> None:
        svc = object.__new__(HybridSearch)
        svc.conn = _Conn(error=True)
        out = HybridSearch._attach_licenses(svc, [{"paper_id": "p1"}])
        self.assertNotIn("license", out[0])

    def test_no_sqlite_connection_is_a_noop(self) -> None:
        svc = object.__new__(HybridSearch)
        svc.conn = None
        hits = [{"paper_id": "p1"}]
        self.assertEqual(HybridSearch._attach_licenses(svc, hits), hits)

    def test_license_line_is_not_boilerplate(self) -> None:
        self.assertFalse(is_boilerplate_line("This article is licensed under CC BY 4.0."))


if __name__ == "__main__":
    unittest.main()
