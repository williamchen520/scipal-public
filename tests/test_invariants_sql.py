"""C-03 SQL invariant tests (no database required)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from scripts.check_invariants import SQL_CHECKS, run


class SqlInvariantTests(unittest.TestCase):
    def test_i5_query_checks_formal_evidence_and_snapshot(self) -> None:
        sql = SQL_CHECKS["I5"]
        self.assertIn("scope = 'formal'", sql)
        self.assertIn("corpus_snapshot_id", sql)

    def test_i10_query_checks_audit_events(self) -> None:
        sql = SQL_CHECKS["I10"]
        self.assertIn("public.audit_events", sql)
        self.assertIn("aggregate_id", sql)

    def test_i6_query_checks_disputed_formal(self) -> None:
        sql = SQL_CHECKS["I6"]
        self.assertIn("arbitration.cases", sql)
        self.assertIn("state = 'disputed'", sql)

    def test_i8_query_checks_human_actor(self) -> None:
        sql = SQL_CHECKS["I8"]
        self.assertIn("claims.claim_card_events", sql)
        self.assertIn("'system'", sql)

    def test_sql_hit_marks_fail(self) -> None:
        with patch("scripts.check_invariants._sql_rows", return_value=["claim_1"]):
            result = run(dsn="postgresql://example")
        by_id = {item["id"]: item for item in result["results"]}
        self.assertEqual(by_id["I5"]["status"], "fail")
        self.assertEqual(by_id["I10"]["status"], "fail")


if __name__ == "__main__":
    unittest.main()
