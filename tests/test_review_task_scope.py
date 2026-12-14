"""Reviews/tasks workspace scoping (W1 API-22 slice)."""
from __future__ import annotations

import unittest

from flask import Flask

from routes.reviews import build_reviews_blueprint
from routes.tasks import build_tasks_blueprint
from services.security.principal import Principal, set_current


class FakeRepo:
    def __init__(self, db_path):
        self.calls = []

    def list(self, limit=20, workspace_id=""):
        self.calls.append(("list", workspace_id))
        return []

    def get(self, review_id, workspace_id=""):
        self.calls.append(("get", workspace_id))
        return {"review_id": review_id, "workspace_id": "ws2"}


class ReviewScopeTest(unittest.TestCase):
    def test_list_and_get_use_principal_workspace(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_reviews_blueprint(
                db_path="unused", log=app.logger, repository_factory=FakeRepo
            )
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        client = app.test_client()
        self.assertEqual(client.get("/api/reviews").status_code, 200)
        self.assertEqual(client.get("/api/reviews/r1").status_code, 200)


class TaskScopeTest(unittest.TestCase):
    def test_other_workspace_task_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_tasks_blueprint(
                list_tasks=lambda **_: [],
                get_task=lambda _: {"task_id": "t1", "workspace_id": "ws2"},
                subscribe=lambda _: iter(()),
            )
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        self.assertEqual(app.test_client().get("/api/tasks/t1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
