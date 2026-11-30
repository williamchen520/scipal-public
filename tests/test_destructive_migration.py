# sql_guard: allow-file
"""Destructive migration preflight (W4 4A M2)."""
from __future__ import annotations

import unittest

from scripts.apply_pg_migration import destructive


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


if __name__ == "__main__":
    unittest.main()
