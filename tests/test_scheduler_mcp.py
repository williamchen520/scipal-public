"""DSH scheduler MCP helper tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))

from scheduler_server import _parse_input, execution_submit, task_create  # noqa: E402


class SchedulerMcpTests(unittest.TestCase):
    def test_parse_empty(self) -> None:
        self.assertEqual(_parse_input(""), {})

    def test_parse_object(self) -> None:
        self.assertEqual(_parse_input('{"paper_id":"p1"}'), {"paper_id": "p1"})

    def test_reject_array(self) -> None:
        with self.assertRaises(ValueError):
            _parse_input("[]")

    def test_execution_submit_forwards_request_json(self) -> None:
        with mock.patch("scheduler_server._call", return_value='{"run_id":"run_1"}') as call:
            response = execution_submit('{"api_version":"v1","workspace_id":"ws_1"}')
        self.assertEqual(response, '{"run_id":"run_1"}')
        self.assertEqual(call.call_args.args[0], "POST")
        self.assertEqual(call.call_args.args[1], "/api/bio/runs")
        self.assertEqual(call.call_args.args[2]["workspace_id"], "ws_1")

    def test_execution_submit_requires_api_version(self) -> None:
        with mock.patch("scheduler_server._call") as call:
            response = execution_submit('{"workspace_id":"ws_1"}')
        self.assertIn("api_version is required", response)
        call.assert_not_called()

    def test_task_create_forwards_priority_and_project_id(self) -> None:
        with mock.patch("scheduler_server._call", return_value='{"task_id":"task_1"}') as call:
            response = task_create(
                "research", "paper_analysis", '{"paper_id":"p1"}',
                priority="high", project_id="project_1",
            )
        self.assertEqual(response, '{"task_id":"task_1"}')
        payload = call.call_args.args[2]
        self.assertEqual(payload["priority"], "high")
        self.assertEqual(payload["project_id"], "project_1")
        self.assertEqual(payload["input"], {"paper_id": "p1"})


if __name__ == "__main__":
    unittest.main()
