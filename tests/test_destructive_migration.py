# sql_guard: allow-file
"""Destructive migration preflight (W4 4A M2)."""
from __future__ import annotations

import unittest

from scripts.apply_pg_migration import destructive, statements


class DestructiveMigrationTest(unittest.TestCase):
    def test_drop_table_is_destructive(self):
        self.assertIn("DROP TABLE", destructive("BEGIN; DROP TABLE public.x; COMMIT;"))

    def test_truncate_is_destructive(self):
        self.assertIn("TRUNCATE", destructive("TRUNCATE public.x;"))

    def test_delete_without_where_is_destructive(self):
        self.assertIn("DELETE without WHERE", destructive("DELETE FROM lib_ws_default.x;"))

    def test_delete_with_where_is_allowed(self):
        self.assertEqual(
            destructive("DELETE FROM public.x WHERE workspace_id='ws_default';"), []
        )

    def test_plain_ddl_is_allowed(self):
        self.assertEqual(destructive("CREATE TABLE IF NOT EXISTS public.x (id text);"), [])

    def test_statements_strip_utf8_bom(self):
        self.assertEqual(
            statements("\ufeffCREATE TABLE public.x (id text);"),
            ["CREATE TABLE public.x (id text);"],
        )
        self.assertEqual(
            statements("CREATE TABLE public.x (id text);\n\ufeffALTER TABLE public.x ADD COLUMN y text;"),
            ["CREATE TABLE public.x (id text);\nALTER TABLE public.x ADD COLUMN y text;"],
        )


if __name__ == "__main__":
    unittest.main()
