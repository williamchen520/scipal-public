"""S9 Phase 1 agent task API helpers."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.agent_tasks import MODES, TYPES, _row, build_agent_tasks_blueprint
from services.security.principal import Principal, set_current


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


if __name__ == "__main__":
    unittest.main()
