"""B4 watch hygiene: exclude journals, explicit topic refresh, generic errors."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.watch import build_watch_blueprint
from services.watch import discovery


class ExcludeJournalTests(unittest.TestCase):
    def test_exclude_wins_over_auto_and_manual(self) -> None:
        existing = [
            {"issn_l": "1111-1111", "name": "Excluded", "source": "exclude"},
            {"issn_l": "3333-3333", "name": "Manual", "source": "manual"},
        ]
        auto = [
            {"issn_l": "1111-1111", "name": "Auto excluded"},
            {"issn_l": "2222-2222", "name": "Auto kept"},
        ]
        rows = discovery.merge_journal_lists(existing, auto)
        by_issn = {row["issn_l"]: row for row in rows}
        self.assertEqual(by_issn["1111-1111"]["source"], "exclude")
        self.assertEqual(by_issn["2222-2222"]["source"], "auto")
        self.assertEqual(by_issn["3333-3333"]["source"], "manual")
        self.assertEqual(
            {row["issn_l"] for row in discovery.active_journals(rows)},
            {"2222-2222", "3333-3333"},
        )


class _Store:
    def connect(self, db_path=None):
        return None

    def get_profile(self, conn, profile_id, owner=None, workspace_id=None):
        return {"id": profile_id, "name": "p", "field_text": "x"}


def make_app(store=None, run_profile=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(
        build_watch_blueprint(
            db_path=":memory:",
            log=app.logger,
            store=store or _Store(),
            run_profile=run_profile,
        )
    )
    return app


class WatchTopicsAndErrorTests(unittest.TestCase):
    def test_topics_requires_explicit_refresh_and_rate_limits(self) -> None:
        app = make_app()
        client = app.test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            with mock.patch.object(
                discovery, "openalex_topic_search", return_value=[{"id": "t"}]
            ) as search:
                plain = client.get("/api/watch/topics?q=cancer")
                self.assertEqual(plain.status_code, 400)
                search.assert_not_called()
                first = client.get("/api/watch/topics?q=cancer&refresh=1")
                self.assertEqual(first.status_code, 200)
                self.assertEqual(first.get_json()["topics"], [{"id": "t"}])
                second = client.get("/api/watch/topics?q=cancer&refresh=1")
                self.assertEqual(second.status_code, 429)

    def test_discover_and_run_errors_do_not_leak_exception_text(self) -> None:
        app = make_app()
        client = app.test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}), mock.patch(
            "routes.watch.pg_read.enabled", return_value=False
        ):
            with mock.patch.object(
                discovery,
                "discover_journals",
                side_effect=RuntimeError("secret internal host 10.0.0.1"),
            ):
                discovered = client.post("/api/watch/profiles/1/discover")
            self.assertEqual(discovered.status_code, 502)
            self.assertEqual(discovered.get_json()["error"], "watch discovery failed")
            self.assertNotIn("secret", discovered.get_data(as_text=True))

        def fail_run(*args, **kwargs):
            raise RuntimeError("secret /internal/path")

        app = make_app(run_profile=fail_run)
        client = app.test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}), mock.patch(
            "routes.watch.pg_read.enabled", return_value=False
        ):
            failed = client.post("/api/watch/profiles/1/run")
        self.assertEqual(failed.status_code, 502)
        self.assertEqual(failed.get_json()["error"], "watch run failed")
        self.assertNotIn("secret", failed.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
