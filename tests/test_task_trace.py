"""S9 task trace tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.scheduler.task_trace import reconstruct, trace_event


class TaskTraceTests(unittest.TestCase):
    def test_reconstruct_transitions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace_event("task_1", "created", status="queued", root=root)
            trace_event("task_1", "claimed", status="running", root=root)
            trace_event("task_1", "completed", status="completed", duration_ms=12, root=root)
            result = reconstruct("task_1", root=root)
        self.assertEqual(result["last_status"], "completed")
        self.assertEqual([item["status"] for item in result["transitions"]], ["queued", "running", "completed"])
        self.assertEqual(len(result["events"]), 3)


if __name__ == "__main__":
    unittest.main()
