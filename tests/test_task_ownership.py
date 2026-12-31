"""M-16: async review/QA tasks are owned by subject + workspace."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from routes.reviews import build_reviews_blueprint
from routes.tasks import build_tasks_blueprint
from services.review.pg_tasks import PGTaskManager
from services.security.principal import Principal, bind_principal, set_current
from services.security.request_scope import current_actor_scope
from services.task_lookup import _review_get
from services import unified_task_manager


class _FakeResult:
    def __init__(self, row=None):
        self._row = row

    def fetchone(self):
        return self._row

    def fetchall(self):
        return [] if self._row is None else [self._row]


class _FakePg:
    def __init__(self, row=None, returning=None):
        self.calls = []
        self.row = row
        self.returning = returning
        self.commits = 0

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if "RETURNING task_id" in sql:
            return _FakeResult(self.returning)
        if sql.lstrip().startswith("SELECT"):
            return _FakeResult(self.row)
        return _FakeResult(None)

    def commit(self):
        self.commits += 1

    def close(self):
        pass


class PgTaskOwnershipTests(unittest.TestCase):
    def test_create_task_writes_principal_scope(self) -> None:
        pg = _FakePg()
        manager = PGTaskManager()
        with mock.patch("services.review.pg_tasks._pg", return_value=pg):
            with bind_principal(
                Principal(user_id="alice", workspace_id="ws1", owner="alice")
            ):
                task_id = manager.create_task("generate_review")
        self.assertTrue(task_id)
        sql, params = pg.calls[0]
        self.assertIn("owner, workspace_id", sql)
        self.assertEqual(params[-2:], ("alice", "ws1"))
        self.assertEqual(pg.commits, 1)

    def test_create_task_local_mode_uses_default_scope(self) -> None:
        pg = _FakePg()
        manager = PGTaskManager()
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}):
            with mock.patch("services.review.pg_tasks._pg", return_value=pg):
                manager.create_task("generate_outline")
        _, params = pg.calls[0]
        self.assertEqual(params[-2:], ("default", "ws_default"))

    def test_scoped_get_cancel_and_running_filter_owner_and_workspace(self) -> None:
        row = {
            "task_id": "t1",
            "type": "generate_review",
            "status": "queued",
            "progress_text": "",
            "result": None,
            "error": None,
            "created_at": "2026-12-29T00:00:00",
            "started_at": None,
            "finished_at": None,
            "progress_pct": 0,
            "params": None,
        }
        pg = _FakePg(row=row, returning={"task_id": "t1"})
        manager = PGTaskManager()
        with mock.patch("services.review.pg_tasks._pg", return_value=pg):
            task = manager.get_task("t1", owner="alice", workspace_id="ws1")
            self.assertEqual(task["task_id"], "t1")
            self.assertEqual(
                set(task),
                {
                    "task_id",
                    "task_type",
                    "status",
                    "progress",
                    "result",
                    "error",
                    "cancelled",
                },
            )
            self.assertTrue(
                manager.cancel_task("t1", owner="alice", workspace_id="ws1")
            )
            manager.get_running_task(owner="alice", workspace_id="ws1")

        get_sql, get_params = pg.calls[0]
        self.assertIn("owner = %s", get_sql)
        self.assertIn("workspace_id = %s", get_sql)
        self.assertEqual(get_params, ("t1", "alice", "ws1"))

        cancel_sql, cancel_params = pg.calls[1]
        self.assertIn("owner = %s", cancel_sql)
        self.assertIn("workspace_id = %s", cancel_sql)
        self.assertEqual(cancel_params[1:], ("t1", "alice", "ws1"))

        running_sql, running_params = pg.calls[2]
        self.assertIn("owner = %s", running_sql)
        self.assertIn("workspace_id = %s", running_sql)
        self.assertEqual(running_params[-2:], ("alice", "ws1"))

    def test_get_task_scope_metadata(self) -> None:
        pg = _FakePg(row={"owner": "alice", "workspace_id": "ws1"})
        manager = PGTaskManager()
        with mock.patch("services.review.pg_tasks._pg", return_value=pg):
            scope = manager.get_task_scope("t1")
        self.assertEqual(scope, {"owner": "alice", "workspace_id": "ws1"})

    def test_scoped_queries_can_never_match_ownerless_legacy_rows(self) -> None:
        pg = _FakePg()
        manager = PGTaskManager()
        with mock.patch("services.review.pg_tasks._pg", return_value=pg):
            manager.get_running_task(owner="alice", workspace_id="ws1")
        sql, _ = pg.calls[0]
        self.assertIn("owner = %s", sql)
        # SQL NULL never equals a bound owner, so pre-migration rows stay hidden.

    def test_auth_required_without_principal_fails_closed(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}):
            with mock.patch("services.security.request_scope.current", return_value=None):
                self.assertEqual(current_actor_scope(), (None, None))


class _ReviewTaskManager:
    def __init__(self, task=None):
        self.task = task
        self.calls = []

    def get_running_task(self, **kwargs):
        self.calls.append(("running", kwargs))
        return self.task

    def get_task(self, task_id, **kwargs):
        self.calls.append(("get", task_id, kwargs))
        return self.task

    def cancel_task(self, task_id, **kwargs):
        self.calls.append(("cancel", task_id, kwargs))
        return self.task is not None


class ReviewTaskRouteOwnershipTests(unittest.TestCase):
    TASK = {
        "task_id": "t1",
        "task_type": "generate_review",
        "status": "running",
        "progress": "working",
        "result": None,
        "error": None,
        "cancelled": False,
    }

    def make_app(self, manager, principal=True):
        app = Flask(__name__)
        app.register_blueprint(
            build_reviews_blueprint(
                db_path=Path("unused.db"),
                log=app.logger,
                get_task_manager=lambda: manager,
            )
        )
        if principal:
            @app.before_request
            def _principal():
                set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
        return app

    def test_task_routes_pass_subject_and_workspace(self) -> None:
        manager = _ReviewTaskManager(task=dict(self.TASK))
        client = self.make_app(manager).test_client()
        running = client.get("/api/review/running_task")
        self.assertEqual(running.status_code, 200)
        self.assertTrue(running.get_json()["running"])

        detail = client.get("/api/review/task/t1")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(set(detail.get_json()), set(self.TASK))

        cancelled = client.post("/api/review/cancel/t1")
        self.assertEqual(cancelled.status_code, 200)
        for call in manager.calls:
            self.assertEqual(call[-1], {"owner": "alice", "workspace_id": "ws1"})
            self.assertEqual(call[-1]["owner"], "alice")
            self.assertEqual(call[-1]["workspace_id"], "ws1")

    def test_other_owner_gets_404_from_all_task_routes(self) -> None:
        manager = _ReviewTaskManager(task=None)
        client = self.make_app(manager).test_client()
        self.assertEqual(client.get("/api/review/task/t1").status_code, 404)
        self.assertEqual(client.post("/api/review/cancel/t1").status_code, 404)
        body = client.get("/api/review/running_task").get_json()
        self.assertFalse(body["running"])

    def test_missing_scope_returns_401(self) -> None:
        manager = _ReviewTaskManager(task=dict(self.TASK))
        app = self.make_app(manager, principal=False)
        with mock.patch("routes.reviews.current_actor_scope", return_value=(None, None)):
            client = app.test_client()
            self.assertEqual(client.get("/api/review/task/t1").status_code, 401)
            self.assertEqual(client.get("/api/review/running_task").status_code, 401)
            self.assertEqual(client.post("/api/review/cancel/t1").status_code, 401)


class UnifiedTaskRouteOwnershipTests(unittest.TestCase):
    TASKS = [
        {"task_id": "own", "owner": "alice", "workspace_id": "ws1"},
        {"task_id": "other", "owner": "bob", "workspace_id": "ws1"},
        {"task_id": "legacy", "task_type": "generate_review", "workspace_id": "ws1"},
        {"task_id": "download", "type": "download", "workspace_id": "ws1"},
    ]

    def make_app(self) -> Flask:
        by_id = {item["task_id"]: item for item in self.TASKS}
        app = Flask(__name__)
        app.register_blueprint(
            build_tasks_blueprint(
                list_tasks=lambda **_: list(self.TASKS),
                get_task=lambda task_id: by_id.get(task_id),
                subscribe=lambda _: iter(()),
            )
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        return app

    def test_list_hides_other_owner_and_legacy_owned_task_types(self) -> None:
        body = self.make_app().test_client().get("/api/tasks").get_json()
        self.assertEqual(
            {item["task_id"] for item in body["tasks"]},
            {"own", "download"},
        )

    def test_detail_hides_other_owner(self) -> None:
        client = self.make_app().test_client()
        self.assertEqual(client.get("/api/tasks/own").status_code, 200)
        self.assertEqual(client.get("/api/tasks/other").status_code, 404)
        self.assertEqual(client.get("/api/tasks/legacy").status_code, 404)

    def test_events_require_visible_task(self) -> None:
        client = self.make_app().test_client()
        self.assertEqual(client.get("/api/tasks/other/events").status_code, 404)
        self.assertEqual(client.get("/api/tasks/own/events").status_code, 200)


class TaskLookupOwnershipTests(unittest.TestCase):
    def test_review_lookup_adds_owner_scope_metadata(self) -> None:
        task = {"task_id": "t1", "status": "running"}

        class Manager:
            def get_task(self, task_id):
                return dict(task)

            def get_task_scope(self, task_id):
                return {"owner": "alice", "workspace_id": "ws1"}

        with mock.patch(
            "services.review.task_manager.task_manager", Manager()
        ):
            result = _review_get("t1")
        self.assertEqual(result["owner"], "alice")
        self.assertEqual(result["workspace_id"], "ws1")


class UnifiedTaskCreateOwnershipTests(unittest.TestCase):
    def test_create_task_writes_principal_scope(self) -> None:
        pg = _FakePg()
        with mock.patch.object(unified_task_manager, "_pg_conn", return_value=pg):
            with bind_principal(
                Principal(user_id="alice", workspace_id="ws1", owner="alice")
            ):
                unified_task_manager.create_task("download", task_id="dl_1")
        sql, params = pg.calls[0]
        self.assertIn("owner, workspace_id", sql)
        self.assertEqual(params[-2:], ("alice", "ws1"))


if __name__ == "__main__":
    unittest.main()
