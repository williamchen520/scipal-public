"""NS-07: watch legacy profile config normalization, backup, and rollback."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from routes.watch import build_watch_blueprint
from scripts.restore_watch_profile_config import restore_statement
from services.watch import pg_read
from services.watch.profile_config import normalize_profile_row
from scripts.migration_hash import canonical_sha256

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "deploy/sql/154_watch_profile_config_normalization.sql"


class NormalizeProfileRowTests(unittest.TestCase):
    def test_language_and_choice_values_are_normalized(self) -> None:
        row = normalize_profile_row(
            {
                "language": " EN ",
                "delivery": "EMAIL",
                "metric_type": "SJR",
                "name": "keep me",
            }
        )
        self.assertEqual(row["language"], "en")
        self.assertEqual(row["delivery"], "dsh")
        self.assertEqual(row["metric_type"], "sjr")
        self.assertEqual(row["name"], "keep me")
        for value in ("fr", "", None, 1):
            with self.subTest(value=value):
                self.assertEqual(
                    normalize_profile_row({"language": value})["language"], "zh"
                )

    def test_numeric_bounds_fall_back_to_defaults(self) -> None:
        row = normalize_profile_row(
            {
                "interval_days": 0,
                "window_days": 400,
                "top_journal_count": 201,
                "max_items": 6,
                "same_journal_limit": "2",
            }
        )
        self.assertEqual(row["interval_days"], 3)
        self.assertEqual(row["window_days"], 7)
        self.assertEqual(row["top_journal_count"], 30)
        self.assertEqual(row["max_items"], 3)
        self.assertEqual(row["same_journal_limit"], 2)
        valid = normalize_profile_row(
            {
                "interval_days": 14.0,
                "window_days": 30,
                "top_journal_count": 50,
                "max_items": 5,
                "same_journal_limit": 1,
            }
        )
        self.assertEqual(valid["interval_days"], 14)
        self.assertEqual(valid["window_days"], 30)
        self.assertEqual(valid["top_journal_count"], 50)
        self.assertEqual(valid["max_items"], 5)
        self.assertEqual(valid["same_journal_limit"], 1)

    def test_enabled_and_metric_min_are_sanitized(self) -> None:
        self.assertEqual(normalize_profile_row({"enabled": 2})["enabled"], 1)
        self.assertEqual(normalize_profile_row({"enabled": "1"})["enabled"], 1)
        self.assertEqual(normalize_profile_row({"enabled": True})["enabled"], 1)
        self.assertEqual(normalize_profile_row({"enabled": 0})["enabled"], 0)
        for value in (-1, 1001, "5", float("inf"), float("nan"), True):
            with self.subTest(value=value):
                self.assertIsNone(normalize_profile_row({"metric_min": value})["metric_min"])
        self.assertEqual(normalize_profile_row({"metric_min": 0})["metric_min"], 0.0)
        self.assertEqual(normalize_profile_row({"metric_min": 500})["metric_min"], 500.0)
        self.assertIsNone(normalize_profile_row({"metric_min": None})["metric_min"])

    def test_partial_rows_are_not_expanded(self) -> None:
        row = {"name": "p", "id": 1}
        self.assertEqual(normalize_profile_row(row), row)
        self.assertIsNone(normalize_profile_row(None))


class WatchRouteNormalizationTests(unittest.TestCase):
    def _client(self, row):
        class Store:
            def connect(self, db_path=None):
                return None

            def list_profiles(self, conn, owner=None, workspace_id=None):
                return [dict(row)]

            def get_profile(self, conn, profile_id, owner=None, workspace_id=None):
                return dict(row) if profile_id == row["id"] else None

        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_watch_blueprint(db_path=":memory:", log=app.logger, store=Store())
        )
        return app.test_client()

    def test_get_list_returns_normalized_profiles(self) -> None:
        row = {
            "id": 1,
            "owner": "default",
            "workspace_id": "ws_default",
            "name": "legacy",
            "language": "fr",
            "interval_days": 0,
            "max_items": 99,
            "metric_min": "bad",
        }
        client = self._client(row)
        with mock.patch.dict("os.environ", {"SCIPAL_AUTH_REQUIRED": "0"}):
            with mock.patch("routes.watch.pg_read.enabled", return_value=False):
                response = client.get("/api/watch/profiles")
                detail = client.get("/api/watch/profiles/1")
        self.assertEqual(response.status_code, 200)
        profile = response.get_json()["profiles"][0]
        self.assertEqual(profile["language"], "zh")
        self.assertEqual(profile["interval_days"], 3)
        self.assertEqual(profile["max_items"], 3)
        self.assertIsNone(profile["metric_min"])
        self.assertEqual(detail.get_json()["language"], "zh")

    def test_pg_read_normalizes_rows(self) -> None:
        class Cursor:
            def fetchall(self):
                return [{"id": 1, "language": "bad", "window_days": 0}]

            def fetchone(self):
                return {"id": 1, "language": "bad", "window_days": 0}

        class Pg:
            def execute(self, sql, params=None):
                return Cursor()

            def close(self):
                return None

        with mock.patch.object(pg_read, "_pg", return_value=Pg()):
            profiles = pg_read.list_profiles()
            detail = pg_read.get_profile(1)
        self.assertEqual(profiles[0]["language"], "zh")
        self.assertEqual(profiles[0]["window_days"], 7)
        self.assertEqual(detail["language"], "zh")
        self.assertEqual(detail["window_days"], 7)


class WatchCleanupMigrationTests(unittest.TestCase):
    def test_migration_backs_up_before_updating_both_schemas(self) -> None:
        sql = MIGRATION.read_text(encoding="utf-8")
        for schema in ("public", "lib_ws_default"):
            self.assertIn(
                f"CREATE TABLE IF NOT EXISTS {schema}.watch_profile_config_backup",
                sql,
            )
            insert = sql.index(f"INSERT INTO {schema}.watch_profile_config_backup")
            update = sql.index(f"UPDATE {schema}.watch_profiles")
            self.assertLess(insert, update)
            self.assertIn("NOT EXISTS", sql)
        self.assertIn("lower(btrim", sql)
        self.assertIn("CASE WHEN interval_days BETWEEN 1 AND 365", sql)
        self.assertIn("ON CONFLICT (profile_id) DO NOTHING", sql)

    def test_migration_is_locked_with_matching_checksum(self) -> None:
        lock = json.loads(
            (ROOT / "deploy/migrations.lock.json").read_text(encoding="utf-8")
        )
        entry = next(
            item
            for item in lock["migrations"]
            if item["file"] == "deploy/sql/154_watch_profile_config_normalization.sql"
        )
        self.assertEqual(entry["sha256"], canonical_sha256(MIGRATION))
        self.assertEqual(entry["version"], "154_watch_profile_config_normalization")

    def test_restore_statement_targets_backup_rows(self) -> None:
        statement = restore_statement("public")
        self.assertIn("FROM public.watch_profile_config_backup", statement)
        self.assertIn("jsonb_populate_record", statement)
        self.assertNotIn("DROP", statement.upper())
        self.assertNotIn("DELETE", statement.upper())
        tenant = restore_statement("lib_ws_default")
        self.assertIn("lib_ws_default.watch_profile_config_backup", tenant)
        with self.assertRaises(ValueError):
            restore_statement("not_a_schema")


if __name__ == "__main__":
    unittest.main()
