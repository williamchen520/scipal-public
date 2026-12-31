"""S9 Phase 1 agent task API helpers."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.agent_tasks import MODES, TYPES, _row, build_agent_tasks_blueprint
from services.security.principal import Principal, set_current
from services.scheduler.project_quota import ProjectAdmissionDecision


class AgentTaskHelpersTests(unittest.TestCase):
    def test_modes_and_types(self) -> None:
        self.assertIn("research", MODES)
        self.assertIn("engineering", MODES)
        self.assertIn("paper_analysis", TYPES)
        self.assertEqual(
            TYPES,
            {
                "paper_analysis",
                "code_rag",
                "hypothesis_collect",
                "plugin_run",
                "plugin_dag",
                "bio_code_author",
                "agent_loop",
                "agent_async",
                "agent_async_result",
            },
        )
        self.assertNotIn("literature_review", TYPES)
        self.assertNotIn("evidence_check", TYPES)

    def test_row_decodes_json(self) -> None:
        row = _row({"task_id": "t1", "input_json": '{"paper_id":"p1"}', "result_json": None})
        self.assertEqual(row["input"], {"paper_id": "p1"})
        self.assertEqual(row["result"], {})
        self.assertNotIn("input_json", row)

    def test_task_detail_can_include_reconstructed_trace(self) -> None:
        class _Cursor:
            def fetchone(self):
                return {
                    "task_id": "task_1", "input_json": "{}", "result_json": None,
                }

        class _Pg:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return _Cursor()

        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", kind="user"))

        with mock.patch("routes.agent_tasks.core_connection", return_value=_Pg()), \
             mock.patch(
                 "routes.agent_tasks.reconstruct",
                 return_value={"task_id": "task_1", "events": []},
             ):
            response = app.test_client().get("/api/agent-tasks/task_1?trace=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["trace"]["task_id"], "task_1")

    def test_project_quota_rejection_blocks_task_creation(self) -> None:
        class _Pg:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", kind="user"))

        decision = ProjectAdmissionDecision(
            project_id="p1", action="reject", reason="project_queue_quota_exceeded",
            priority=5, task_id="",
        )
        pg = _Pg()
        with mock.patch("routes.agent_tasks.ProjectQuotaService") as quota, \
             mock.patch("routes.agent_tasks.core_connection", return_value=pg) as connection:
            quota.return_value.admission_in_transaction.return_value = decision
            response = app.test_client().post("/api/agent-tasks", json={
                "mode": "research", "type": "paper_analysis",
                "input": {"paper_id": "p1", "priority": "high"},
                "project_id": "p1",
            })
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.get_json()["code"], "project_queue_quota_exceeded")
        quota.return_value.admission_in_transaction.assert_called_once_with(
            pg, "p1", task_type="paper_analysis", priority=0, actor="alice",
        )
        connection.assert_called_once()

    def test_idempotency_replay_returns_before_quota_admission(self) -> None:
        class _Cursor:
            def fetchone(self):
                return {
                    "task_id": "task_existing", "run_id": "run_existing",
                    "mode": "research", "type": "paper_analysis", "status": "queued",
                    "input_json": "{}", "result_json": None,
                    "idempotency_key": "idem_1", "created_by": "alice",
                }

        class _Pg:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return _Cursor()

        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", kind="user"))

        with mock.patch("routes.agent_tasks.ProjectQuotaService") as quota, \
             mock.patch("routes.agent_tasks.core_connection", return_value=_Pg()):
            response = app.test_client().post("/api/agent-tasks", json={
                "mode": "research", "type": "paper_analysis",
                "input": {"paper_id": "p1"}, "project_id": "p1",
                "idempotency_key": "idem_1",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["task_id"], "task_existing")
        quota.return_value.admission_in_transaction.assert_not_called()

    def test_concurrent_idempotency_conflict_returns_existing_task(self) -> None:
        class _Cursor:
            def __init__(self, row):
                self.row = row

            def fetchone(self):
                return self.row

        class _Pg:
            def __init__(self):
                self.selects = 0
                self.rolled_back = False

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, query, params=None):
                if "WHERE idempotency_key" in query:
                    self.selects += 1
                    if self.selects == 1:
                        return _Cursor(None)
                    return _Cursor({
                        "task_id": "task_existing", "run_id": "run_existing",
                        "mode": "research", "type": "paper_analysis",
                        "status": "queued", "input_json": "{}",
                        "result_json": None, "idempotency_key": "idem_1",
                        "created_by": "alice",
                    })
                if "INSERT INTO agent_tasks" in query:
                    return _Cursor(None)
                return _Cursor(None)

            def rollback(self):
                self.rolled_back = True

            def commit(self):
                pass

        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", kind="user"))

        pg = _Pg()
        with mock.patch("routes.agent_tasks.core_connection", return_value=pg):
            response = app.test_client().post("/api/agent-tasks", json={
                "mode": "research", "type": "paper_analysis",
                "input": {"paper_id": "p1"}, "idempotency_key": "idem_1",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["task_id"], "task_existing")
        self.assertTrue(pg.rolled_back)

    def test_invalid_timeout_is_rejected_before_quota_admission(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", kind="user"))

        with mock.patch("routes.agent_tasks.ProjectQuotaService") as quota, \
             mock.patch("routes.agent_tasks.core_connection") as connection:
            response = app.test_client().post("/api/agent-tasks", json={
                "mode": "research", "type": "paper_analysis",
                "input": {"paper_id": "p1"}, "project_id": "p1",
                "timeout_seconds": 0,
            })
        self.assertEqual(response.status_code, 400)
        quota.return_value.admission_in_transaction.assert_not_called()
        connection.assert_not_called()


class AgentTaskWriteRouteTests(unittest.TestCase):
    def _client(self, principal=True):
        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())
        if principal:
            @app.before_request
            def _set_principal():
                set_current(Principal(user_id="alice", kind="user"))
        return app.test_client()

    def test_requires_principal(self) -> None:
        client = self._client(principal=False)
        self.assertEqual(
            client.post(
                "/api/agent-tasks",
                json={"mode": "research", "type": "paper_analysis", "input": {}},
            ).status_code,
            401,
        )
        self.assertEqual(client.post("/api/agent-tasks/t1/cancel").status_code, 401)
        self.assertEqual(
            client.post(
                "/api/agent-tasks/t1/decision", json={"decision": "approve"}
            ).status_code,
            401,
        )

    def test_invalid_mode_and_type_rejected(self) -> None:
        client = self._client()
        with mock.patch("routes.agent_tasks.core_connection") as connection:
            bad_mode = client.post(
                "/api/agent-tasks",
                json={"mode": "ops", "type": "paper_analysis", "input": {}},
            )
            bad_type = client.post(
                "/api/agent-tasks",
                json={"mode": "research", "type": "literal", "input": {}},
            )
        self.assertEqual(bad_mode.status_code, 400)
        self.assertEqual(bad_type.status_code, 400)
        connection.assert_not_called()

    def _cancel_pg(self, status, updated_status=None):
        class _Cursor:
            def __init__(self, row):
                self.row = row

            def fetchone(self):
                return self.row

        class _Pg:
            def __init__(self):
                self.committed = False

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, sql, params=None):
                if "FOR UPDATE" in sql:
                    if status is None:
                        return _Cursor(None)
                    return _Cursor({
                        "task_id": "task_1", "status": status,
                        "input_json": "{}", "result_json": None,
                    })
                return _Cursor({
                    "task_id": "task_1", "status": updated_status or "cancelled",
                    "input_json": "{}", "result_json": None,
                })

            def commit(self):
                self.committed = True

        return _Pg()

    def test_cancel_queued_task(self) -> None:
        client = self._client()
        pg = self._cancel_pg("queued")
        with mock.patch("routes.agent_tasks.core_connection", return_value=pg):
            response = client.post("/api/agent-tasks/task_1/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "cancelled")
        self.assertTrue(pg.committed)

    def test_cancel_missing_terminal_and_running(self) -> None:
        client = self._client()
        with mock.patch(
            "routes.agent_tasks.core_connection", return_value=self._cancel_pg(None)
        ):
            missing = client.post("/api/agent-tasks/task_1/cancel")
        self.assertEqual(missing.status_code, 404)
        with mock.patch(
            "routes.agent_tasks.core_connection",
            return_value=self._cancel_pg("completed"),
        ):
            terminal = client.post("/api/agent-tasks/task_1/cancel")
        self.assertEqual(terminal.status_code, 409)
        self.assertIn("already completed", terminal.get_json()["error"])
        with mock.patch(
            "routes.agent_tasks.core_connection",
            return_value=self._cancel_pg("running"),
        ):
            running = client.post("/api/agent-tasks/task_1/cancel")
        self.assertEqual(running.status_code, 409)
        self.assertIn("cooperative cancel", running.get_json()["error"])

    def test_decision_value_error_returns_409(self) -> None:
        client = self._client()
        with mock.patch(
            "services.scheduler.hitl.decide",
            side_effect=ValueError("task is not waiting for decision"),
        ):
            response = client.post(
                "/api/agent-tasks/t1/decision", json={"decision": "approve"}
            )
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
