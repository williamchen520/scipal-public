"""INJ-06 placeholder conversion tests."""

from __future__ import annotations

import unittest

from services.db.pg_sqlite_compat import convert_placeholders


class ConvertPlaceholdersTests(unittest.TestCase):
    def test_bind_placeholders(self) -> None:
        self.assertEqual(
            convert_placeholders("SELECT * FROM t WHERE a=? AND b IN (?,?)"),
            "SELECT * FROM t WHERE a=%s AND b IN (%s,%s)",
        )

    def test_quoted_question_mark_is_kept(self) -> None:
        self.assertEqual(
            convert_placeholders("SELECT '?' FROM t WHERE a=?"),
            "SELECT '?' FROM t WHERE a=%s",
        )

    def test_doubled_quote_is_kept(self) -> None:
        self.assertEqual(
            convert_placeholders("SELECT 'it''s ?' FROM t WHERE a=?"),
            "SELECT 'it''s ?' FROM t WHERE a=%s",
        )

    def test_between_placeholders_are_converted(self) -> None:
        self.assertEqual(
            convert_placeholders(
                "SELECT * FROM t WHERE paper_id=? AND sequence BETWEEN ? AND ?"
            ),
            "SELECT * FROM t WHERE paper_id=%s AND sequence BETWEEN %s AND %s",
        )

    def test_jsonb_question_operator_is_preserved(self) -> None:
        self.assertEqual(
            convert_placeholders("SELECT * FROM t WHERE data ? 'key'"),
            "SELECT * FROM t WHERE data ? 'key'",
        )

    def test_jsonb_any_all_operators_are_preserved(self) -> None:
        for sql in ("SELECT * FROM t WHERE data ?| %s", "SELECT * FROM t WHERE data ?& %s"):
            self.assertEqual(convert_placeholders(sql), sql)


if __name__ == "__main__":
    unittest.main()
