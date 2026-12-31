"""M-17 + M-18: watch profiles/runs/items and papers are workspace/owner scoped."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.watch import build_watch_blueprint
from services.security.principal import Principal, set_current
from services.watch import pg_store, runner


class _FakeWatchStore:
    def __init__(self) -> None:
        self.calls = []
        self.profile = {"id": 1, "owner": "alice", "workspace_id": "ws1", "name": "p"}
        self.run = {"id": 1, "owner": "alice", "workspace_id": "ws1"}
        self.journals: list = []

    def connect(self, db_path=None):
        return None

    def list_profiles(self, conn, owner=None, workspace_id=None):
        self.calls.append(("list", owner, workspace_id))
        return []

    def get_profile(self, conn, profile_id, owner=None, workspace_id=None):
        self.calls.append(("get", profile_id, owner, workspace_id))
        row = self.profile
        if not row:
            return None
        if owner is not None and row.get("owner") != owner:
            return None
        if workspace_id is not None and row.get("workspace_id") != workspace_id:
            return None
        return row

    def create_profile(self, conn, data):
        self.calls.append(("create", data))
        return 1

    def list_journals(self, conn, profile_id):
        self.calls.append(("list_journals", profile_id))
        return list(self.journals)

    def set_journals(self, conn, profile_id, entries, workspace_id=None):
        self.calls.append(("set_journals", profile_id, entries, workspace_id))
        self.journals = list(entries)
        return self.journals

    def get_run(self, conn, run_id):
        self.calls.append(("run", run_id))
        return self.run


def make_app(store, principal=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(
        build_watch_blueprint(db_path=":memory:", log=app.logger, store=store)
    )
    if principal is not None:
        @app.before_request
        def _principal():
            set_current(principal)
    return app


class WatchRouteTenancyTests(unittest.TestCase):
    def test_list_profiles_uses_principal_owner_and_workspace(self) -> None:
        store = _FakeWatchStore()
        client = make_app(
            store, Principal(user_id="alice", workspace_id="ws1", owner="alice")
        ).test_client()
        with mock.patch("routes.watch.pg_read.enabled", return_value=False):
            response = client.get("/api/watch/profiles")
        self.assertEqual(response.status_code, 200)
        self.assertIn(("list", "alice", "ws1"), store.calls)

    def test_create_profile_writes_owner_and_workspace(self) -> None:
        store = _FakeWatchStore()
        client = make_app(
            store, Principal(user_id="alice", workspace_id="ws1", owner="alice")
        ).test_client()
        response = client.post("/api/watch/profiles", json={"name": "cancer"})
        self.assertEqual(response.status_code, 201)
        created = [call[1] for call in store.calls if call[0] == "create"][0]
        self.assertEqual(created["owner"], "alice")
        self.assertEqual(created["workspace_id"], "ws1")

    def test_cross_workspace_run_is_404(self) -> None:
        store = _FakeWatchStore()
        store.run = {"id": 1, "owner": "alice", "workspace_id": "ws2"}
        client = make_app(
            store, Principal(user_id="alice", workspace_id="ws1", owner="alice")
        ).test_client()
        response = client.get("/api/watch/runs/1")
        self.assertEqual(response.status_code, 404)

    def test_auth_required_without_principal_is_401(self) -> None:
        store = _FakeWatchStore()
        client = make_app(store).test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}):
            response = client.get("/api/watch/profiles")
        self.assertEqual(response.status_code, 401)

    def test_local_auth_disabled_keeps_default_scope(self) -> None:
        store = _FakeWatchStore()
        client = make_app(store).test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            with mock.patch("routes.watch.pg_read.enabled", return_value=False):
                response = client.get("/api/watch/profiles")
        self.assertEqual(response.status_code, 200)
        self.assertIn(("list", "default", "ws_default"), store.calls)

    def test_journals_requires_profile_and_roundtrips(self) -> None:
        store = _FakeWatchStore()
        client = make_app(
            store, Principal(user_id="alice", workspace_id="ws1", owner="alice")
        ).test_client()
        listed = client.get("/api/watch/profiles/1/journals")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.get_json()["journals"], [])
        updated = client.put(
            "/api/watch/profiles/1/journals",
            json={"journals": [{"journal": "J"}]},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["journals"][0]["journal"], "J")
        self.assertEqual(updated.get_json()["journals"][0]["source"], "manual")
        store.profile = None
        missing = client.get("/api/watch/profiles/1/journals")
        self.assertEqual(missing.status_code, 404)


class _ActionStore:
    def __init__(self) -> None:
        self.calls = []
        self.profile = {"id": 1, "owner": "alice", "workspace_id": "ws1", "name": "p"}
        self.run = {"id": 1, "owner": "alice", "workspace_id": "ws1"}
        self.item_row = {"owner": "alice", "workspace_id": "ws1"}
        self.items = [{"id": 10}, {"id": 11}]

    def connect(self, db_path=None):
        return _ActionConn(self.item_row)

    def get_profile(self, conn, profile_id, owner=None, workspace_id=None):
        row = self.profile
        if row is None:
            return None
        if owner is not None and row.get("owner") != owner:
            return None
        if workspace_id is not None and row.get("workspace_id") != workspace_id:
            return None
        return row

    def get_run(self, conn, run_id):
        return self.run

    def list_items(self, conn, run_id):
        return self.items

    def mark_item_read(self, conn, item_id):
        self.calls.append(("read", item_id))

    def set_item_feedback(self, conn, item_id, value):
        self.calls.append(("feedback", item_id, value))


class _ActionCursor:
    def __init__(self, row) -> None:
        self.row = row

    def fetchone(self):
        return self.row


class _ActionConn:
    def __init__(self, item_row) -> None:
        self.item_row = item_row

    def execute(self, sql, params=None):
        return _ActionCursor(self.item_row)

    def close(self):
        return None


class WatchActionRouteTests(unittest.TestCase):
    def _app(self, store, principal=None, run_profile=None):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_watch_blueprint(
                db_path=":memory:",
                log=app.logger,
                store=store,
                run_profile=run_profile,
            )
        )
        if principal is not None:
            @app.before_request
            def _principal():
                set_current(principal)
        return app

    def _client(self, store, run_profile=None):
        principal = Principal(user_id="alice", workspace_id="ws1", owner="alice")
        return self._app(store, principal, run_profile).test_client()

    def test_feedback_validates_and_marks_visible_item(self) -> None:
        store = _ActionStore()
        client = self._client(store)
        with mock.patch("routes.watch.pg_store.enabled", return_value=False):
            valid = client.post(
                "/api/watch/items/10/feedback", json={"feedback": "useful"}
            )
            invalid = client.post(
                "/api/watch/items/10/feedback", json={"feedback": "maybe"}
            )
            store.item_row = {"owner": "bob", "workspace_id": "ws2"}
            hidden = client.post(
                "/api/watch/items/10/feedback", json={"feedback": "useful"}
            )
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.get_json()["feedback"], "useful")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(store.calls, [("feedback", 10, "useful")])

    def test_read_item_marks_only_visible_item(self) -> None:
        store = _ActionStore()
        client = self._client(store)
        with mock.patch("routes.watch.pg_store.enabled", return_value=False):
            visible = client.post("/api/watch/items/10/read")
            store.item_row = {"owner": "bob", "workspace_id": "ws2"}
            hidden = client.post("/api/watch/items/10/read")
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(store.calls, [("read", 10)])

    def test_read_all_marks_run_items(self) -> None:
        store = _ActionStore()
        client = self._client(store)
        response = client.post("/api/watch/runs/1/read-all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(store.calls, [("read", 10), ("read", 11)])

    def test_read_all_rejects_cross_workspace_run(self) -> None:
        store = _ActionStore()
        store.run = {"id": 1, "owner": "alice", "workspace_id": "ws2"}
        client = self._client(store)
        response = client.post("/api/watch/runs/1/read-all")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(store.calls, [])

    def test_discover_returns_journals_and_missing_profile_404(self) -> None:
        store = _ActionStore()
        client = self._client(store)
        with mock.patch(
            "routes.watch.discovery.discover_journals",
            return_value=[{"journal": "J"}],
        ) as discover:
            response = client.post("/api/watch/profiles/1/discover")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["journals"][0]["journal"], "J")
        discover.assert_called_once()
        store.profile = None
        missing = client.post("/api/watch/profiles/1/discover")
        self.assertEqual(missing.status_code, 404)

    def test_run_success_missing_profile_and_value_error(self) -> None:
        store = _ActionStore()
        client = self._client(store, run_profile=lambda db, pid: {"ok": True})
        response = client.post("/api/watch/profiles/1/run")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])
        store.profile = None
        missing = client.post("/api/watch/profiles/1/run")
        self.assertEqual(missing.status_code, 404)
        store.profile = {"id": 1, "owner": "alice", "workspace_id": "ws1", "name": "p"}
        client = self._client(
            store,
            run_profile=lambda db, pid: (_ for _ in ()).throw(ValueError("gone")),
        )
        invalid = client.post("/api/watch/profiles/1/run")
        self.assertEqual(invalid.status_code, 404)


class WatchRunnerTenancyTests(unittest.TestCase):
    def test_paper_id_is_workspace_scoped_but_default_stable(self) -> None:
        default_id = runner._paper_id("10.1/x", "Title")
        self.assertEqual(default_id, runner._paper_id("10.1/x", "Title", "ws_default"))
        self.assertNotEqual(default_id, runner._paper_id("10.1/x", "Title", "ws_a"))
        self.assertNotEqual(
            runner._paper_id("10.1/x", "Title", "ws_a"),
            runner._paper_id("10.1/x", "Title", "ws_b"),
        )

    def test_ingest_abstract_writes_workspace(self) -> None:
        class FakePg:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append((sql, params))

            def commit(self):
                pass

            def close(self):
                pass

        pg = FakePg()
        candidate = {"doi": "10.1/x", "title": "Title", "abstract": "A"}
        with mock.patch("services.watch.runner._pg_mode", return_value=True):
            with mock.patch(
                "services.db.pg_pool.pg_connection", return_value=pg
            ):
                paper_id = runner.ingest_abstract(None, candidate, "ws_a")
        sql, params = pg.calls[0]
        self.assertIn("workspace_id", sql)
        self.assertEqual(params[-1], "ws_a")
        self.assertEqual(
            paper_id, runner._paper_id("10.1/x", "Title", "ws_a")
        )

    def test_paper_exists_filters_workspace(self) -> None:
        class FakePg:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append((sql, params))
                return self

            def fetchone(self):
                return {"paper_id": "p"}

            def close(self):
                pass

        pg = FakePg()
        with mock.patch("services.watch.pg_store._pg", return_value=pg):
            self.assertEqual(pg_store.paper_exists(None, "10.1/x", "ws_a"), "p")
        sql, params = pg.calls[0]
        self.assertIn("workspace_id = %s", sql)
        self.assertEqual(params, ("10.1/x", "ws_a"))

    def test_run_profile_passes_profile_workspace_to_run(self) -> None:
        class Store:
            def __init__(self):
                self.created = []
                self.profile = {
                    "id": 1,
                    "owner": "alice",
                    "workspace_id": "ws_a",
                    "name": "p",
                    "window_days": 7,
                    "interval_days": 3,
                    "field_text": "",
                    "keywords": "",
                    "max_items": 1,
                    "same_journal_limit": 2,
                }

            def connect(self, db_path=None):
                return None

            def get_profile(self, conn, profile_id, *args, **kwargs):
                return self.profile

            def create_run(
                self,
                conn,
                profile_id,
                start,
                end,
                owner="default",
                workspace_id="ws_default",
            ):
                self.created.append((owner, workspace_id))
                return 1

            def list_journals(self, conn, profile_id):
                return []

            def journal_metrics(self, conn, issns):
                return {}

            def get_run(self, conn, run_id):
                return {"id": 1, "owner": "alice", "workspace_id": "ws_a"}

            def finish_run(self, conn, run_id, **stats):
                pass

            def update_profile(self, conn, profile_id, updates):
                pass

        store = Store()
        result = runner.run_profile(
            ":memory:",
            1,
            candidate_fn=lambda *args, **kwargs: [],
            store=store,
        )
        self.assertEqual(result["run_id"], 1)
        self.assertEqual(store.created, [("alice", "ws_a")])


if __name__ == "__main__":
    unittest.main()
