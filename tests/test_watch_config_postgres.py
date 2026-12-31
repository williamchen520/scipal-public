"""M-20 + M-21: watch interval validation and PostgreSQL-only behavior."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.watch import build_watch_blueprint
from services.watch import discovery, pg_store, runner
from services.watch.errors import WatchStoreError


class ValidationTests(unittest.TestCase):
    def test_interval_bounds_and_types(self) -> None:
        self.assertEqual(pg_store.validate_interval_days(1), 1)
        self.assertEqual(pg_store.validate_interval_days(365), 365)
        for value in (0, -1, 366, "3", 1.5, True, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                pg_store.validate_interval_days(value)

    def test_runner_clamps_legacy_bad_values(self) -> None:
        for value in (0, -5, 366, "bad", None, True):
            with self.subTest(value=value):
                self.assertEqual(runner._interval_days({"interval_days": value}), 3)
        self.assertEqual(runner._interval_days({"interval_days": 7}), 7)

    def test_runner_clamps_legacy_numeric_config(self) -> None:
        for value in (0, 6, 366, "bad", None, True):
            with self.subTest(value=value):
                self.assertEqual(
                    runner._profile_int(
                        {"max_items": value}, "max_items", 3, 1, 5
                    ),
                    3,
                )
        self.assertEqual(
            runner._profile_int({"window_days": 7}, "window_days", 7, 1, 365),
            7,
        )

    def test_profile_config_validation(self) -> None:
        valid = pg_store.validate_profile_config(
            {
                "language": " EN ",
                "delivery": "DSH",
                "metric_type": "OpenAlex",
                "window_days": 7,
                "top_journal_count": 30,
                "max_items": 5,
                "same_journal_limit": 2,
                "enabled": True,
                "metric_min": 0,
            }
        )
        self.assertEqual(valid["language"], "en")
        self.assertEqual(valid["delivery"], "dsh")
        self.assertEqual(valid["metric_type"], "openalex")
        self.assertEqual(valid["enabled"], 1)
        self.assertEqual(valid["metric_min"], 0.0)
        invalid = [
            ("language", "fr"),
            ("delivery", "email"),
            ("metric_type", "unknown"),
            ("window_days", 0),
            ("window_days", 366),
            ("window_days", "7"),
            ("window_days", True),
            ("top_journal_count", 201),
            ("max_items", 6),
            ("same_journal_limit", 6),
            ("enabled", 2),
            ("enabled", "1"),
            ("metric_min", -1),
            ("metric_min", "5"),
            ("metric_min", float("inf")),
        ]
        for field, value in invalid:
            with self.subTest(field=field, value=value), self.assertRaises(
                ValueError
            ):
                pg_store.validate_profile_config({field: value})

    def test_profile_store_validates_before_write(self) -> None:
        with mock.patch.object(
            pg_store.pg_writes, "create_profile", return_value=9
        ) as create:
            self.assertEqual(pg_store.create_profile(None, {"name": "x"}), 9)
            payload = create.call_args.args[0]
        self.assertEqual(payload["language"], "zh")
        self.assertEqual(payload["delivery"], "dsh")
        self.assertEqual(payload["metric_type"], "openalex")
        self.assertEqual(payload["max_items"], 3)
        with mock.patch.object(
            pg_store.pg_writes, "create_profile", return_value=9
        ), self.assertRaises(ValueError):
            pg_store.create_profile(None, {"name": "x", "language": "fr"})
        with mock.patch.object(
            pg_store.pg_writes, "update_profile"
        ) as update, self.assertRaises(ValueError):
            pg_store.update_profile(None, 1, {"max_items": 6})
        update.assert_not_called()
        with mock.patch.object(pg_store.pg_writes, "update_profile") as update:
            pg_store.update_profile(None, 1, {"max_items": 5})
        update.assert_called_once_with(1, {"max_items": 5})

    def test_feedback_validation(self) -> None:
        for value in ("useful", "not_useful"):
            self.assertEqual(pg_store.validate_feedback(value), value)
        for value in ("", "UP", "useful ", None, 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                pg_store.validate_feedback(value)


class _Store:
    def __init__(self, fail_watch_store=False):
        self.calls = []
        self.profile = {"id": 1, "owner": "default", "workspace_id": "ws_default", "name": "p"}
        self.fail_watch_store = fail_watch_store

    def connect(self, db_path=None):
        return None

    def list_profiles(self, conn, owner=None, workspace_id=None):
        if self.fail_watch_store:
            raise WatchStoreError("watch requires PostgreSQL")
        return []

    def get_profile(self, conn, profile_id, owner=None, workspace_id=None):
        if profile_id != 1:
            return None
        return self.profile

    def create_profile(self, conn, data):
        pg_store.validate_interval_days(data.get("interval_days", 3))
        self.calls.append(("create", data))
        return 1

    def update_profile(self, conn, profile_id, data):
        if "interval_days" in data:
            pg_store.validate_interval_days(data["interval_days"])
        self.calls.append(("update", profile_id, data))


class WatchRouteConfigTests(unittest.TestCase):
    def make_client(self, store):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_watch_blueprint(db_path=":memory:", log=app.logger, store=store)
        )
        return app.test_client()

    def test_create_rejects_invalid_interval(self) -> None:
        store = _Store()
        client = self.make_client(store)
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            for value in (0, -1, 366, "3", 1.5, True):
                with self.subTest(value=value):
                    response = client.post(
                        "/api/watch/profiles",
                        json={"name": "x", "interval_days": value},
                    )
                    self.assertEqual(response.status_code, 400)
            ok = client.post(
                "/api/watch/profiles", json={"name": "x", "interval_days": 7}
            )
            self.assertEqual(ok.status_code, 201)
        created = [call[1] for call in store.calls if call[0] == "create"]
        self.assertEqual(created[-1]["interval_days"], 7)

    def test_update_rejects_invalid_interval(self) -> None:
        store = _Store()
        client = self.make_client(store)
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            self.assertEqual(
                client.put(
                    "/api/watch/profiles/1", json={"interval_days": -1}
                ).status_code,
                400,
            )
            self.assertEqual(
                client.put(
                    "/api/watch/profiles/1", json={"interval_days": 14}
                ).status_code,
                200,
            )
        updates = [call[2] for call in store.calls if call[0] == "update"]
        self.assertEqual(updates, [{"interval_days": 14}])

    def test_watch_store_unavailable_returns_503_guidance(self) -> None:
        client = self.make_client(_Store(fail_watch_store=True))
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            with mock.patch("routes.watch.pg_read.enabled", return_value=False):
                response = client.get("/api/watch/profiles")
        self.assertEqual(response.status_code, 503)
        self.assertIn("PostgreSQL", response.get_json()["error"])


class WatchPostgresOnlyTests(unittest.TestCase):
    def test_store_is_always_postgres(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_WATCH_ALLOW_SQLITE_REPO": "1"}):
            self.assertTrue(pg_store.enabled())
            self.assertIs(discovery._store(), pg_store)
            self.assertTrue(runner._pg_mode())

    def test_missing_postgres_config_has_clear_error(self) -> None:
        with mock.patch.object(
            pg_store, "pg_connection", side_effect=RuntimeError("DSN missing")
        ):
            with self.assertRaises(WatchStoreError) as ctx:
                pg_store._pg()
        self.assertIn("PostgreSQL", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
