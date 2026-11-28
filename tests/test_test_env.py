"""Test DSN guard tests."""

from __future__ import annotations

import unittest

from scripts.test_env import database_name, validate_env


class TestEnvTests(unittest.TestCase):
    def test_database_name(self) -> None:
        self.assertEqual(database_name("postgresql://u:p@h:5433/scipal_test_core"), "scipal_test_core")

    def test_production_is_rejected(self) -> None:
        env = {
            "SCIPAL_PG_DSN": "postgresql://u:p@h:5433/scipal_core",
            "SCIPAL_CORE_DSN": "postgresql://u:p@h:5433/scipal_core",
            "SCIPAL_PG_CORPUS_DSN": "postgresql://u:p@h:5433/scipal_rebuild",
        }
        self.assertTrue(validate_env(env))

    def test_test_db_is_allowed(self) -> None:
        env = {
            "SCIPAL_PG_DSN": "postgresql://u:p@h:5433/scipal_test_core",
            "SCIPAL_CORE_DSN": "postgresql://u:p@h:5433/scipal_test_core",
            "SCIPAL_PG_CORPUS_DSN": "postgresql://u:p@h:5433/scipal_test_corpus",
        }
        self.assertEqual(validate_env(env), [])


if __name__ == "__main__":
    unittest.main()
