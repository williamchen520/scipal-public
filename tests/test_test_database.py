"""T4 test database naming and environment rewrite tests."""

from __future__ import annotations

import unittest

from scripts.test_database import (
    TestDatabaseError,
    isolated_database_name,
    rewrite_database_name,
    rewrite_env,
    validate_isolated_env,
)


class TestDatabaseIsolationTests(unittest.TestCase):
    def test_strict_env_requires_test_database(self):
        env = {
            "SCIPAL_PG_DSN": "postgresql://u:p@h:5433/scipal_staging_core",
            "SCIPAL_CORE_DSN": "postgresql://u:p@h:5433/scipal_staging_core",
            "SCIPAL_PG_CORPUS_DSN": "postgresql://u:p@h:5433/scipal_staging_rebuild",
        }
        errors = validate_isolated_env(env)
        self.assertTrue(any("isolated env requires a *test* database" in error for error in errors))

    def test_isolated_name_contains_run_and_shard(self):
        name = isolated_database_name("scipal_test_core", "run-123", 2)
        self.assertTrue(name.startswith("scipal_test_core_"))
        self.assertTrue(name.endswith("_2"))
        self.assertLessEqual(len(name), 63)
        self.assertNotEqual(name, isolated_database_name("scipal_test_core", "run-123", 1))

    def test_isolated_name_rejects_non_test_base(self):
        with self.assertRaises(TestDatabaseError):
            isolated_database_name("scipal_core", "run", 1)

    def test_rewrite_database_preserves_credentials_and_host(self):
        rewritten = rewrite_database_name(
            "postgresql://user:secret@127.0.0.1:5433/scipal_test_core?sslmode=disable",
            "scipal_test_core_run_1",
        )
        self.assertIn("user:secret@127.0.0.1:5433", rewritten)
        self.assertTrue(rewritten.endswith("/scipal_test_core_run_1?sslmode=disable"))

    def test_rewrite_env_uses_same_target_for_shared_base_and_skips_admin(self):
        env = {
            "SCIPAL_TEST_ADMIN_DSN": "postgresql://admin:p@h:5433/scipal_test_admin",
            "SCIPAL_PG_DSN": "postgresql://app:p@h:5433/scipal_test_core",
            "SCIPAL_CORE_DSN": "postgresql://app:p@h:5433/scipal_test_core",
            "SCIPAL_PG_CORPUS_DSN": "postgresql://app:p@h:5433/scipal_test_corpus",
        }
        result, targets = rewrite_env(env, "run-abc", 1)
        self.assertEqual(len(targets), 2)
        self.assertEqual(result["SCIPAL_TEST_ADMIN_DSN"], env["SCIPAL_TEST_ADMIN_DSN"])
        self.assertIn(targets["scipal_test_core"], result["SCIPAL_PG_DSN"])
        self.assertIn(targets["scipal_test_core"], result["SCIPAL_CORE_DSN"])
        self.assertIn(targets["scipal_test_corpus"], result["SCIPAL_PG_CORPUS_DSN"])


if __name__ == "__main__":
    unittest.main()
