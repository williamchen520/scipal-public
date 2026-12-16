from __future__ import annotations

import unittest
from pathlib import Path

from scripts.apply_pg_migration import statements
from scripts.backfill_phase0 import TABLES, _quote

MIGRATION = Path("build_db/migrations/20261102_phase0_parity.sql")


class Phase0MigrationTests(unittest.TestCase):
    def test_statements_keep_whole_script(self):
        sql = MIGRATION.read_text(encoding="utf-8")
        parts = statements(sql)
        self.assertEqual(len(parts), 1)
        self.assertIn("BEGIN", parts[0].upper())
        self.assertIn("COMMIT", parts[0].upper())
        self.assertEqual(parts[0], sql.strip())

    def test_statements_strip_sql_guard_marker(self):
        sql = "# sql_guard: allow-file\n-- body\nCREATE TABLE example (id integer);\n"
        self.assertEqual(
            statements(sql),
            ["-- body\nCREATE TABLE example (id integer);"],
        )

    def test_migration_covers_phase0_tables(self):
        sql = MIGRATION.read_text(encoding="utf-8")
        for table in TABLES:
            if table == "experiment_runs":
                self.assertIn("ALTER TABLE experiment_runs", sql)  # sql_guard: allow
            else:
                self.assertIn(f"CREATE TABLE IF NOT EXISTS {table}", sql)

    def test_quote_identifier(self):
        self.assertEqual(_quote('a"b'), '"a""b"')


if __name__ == "__main__":
    unittest.main()
