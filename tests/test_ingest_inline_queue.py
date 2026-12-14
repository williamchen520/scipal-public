"""BATCH-03: inline ingest uses one worker and a bounded queue."""

from __future__ import annotations

import queue
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.search.ingest import IngestQueueFull, IngestService


class FakeTasks:
    def __init__(self):
        self.rows = {}

    def create(self, task_id, **kwargs):
        self.rows[task_id] = kwargs

    def set(self, task_id, **kwargs):
        self.rows.setdefault(task_id, {}).update(kwargs)


class InlineQueueTests(unittest.TestCase):
    def test_second_submit_into_full_queue_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            svc = IngestService(db_path=Path(tmp) / "x.db", xml_dir=Path(tmp))
            svc.tasks = FakeTasks()
            svc._inline_worker = mock.Mock(is_alive=lambda: True)
            svc._inline_queue = queue.Queue(maxsize=1)
            svc.start(["PMC1"])
            with self.assertRaises(IngestQueueFull):
                svc.start(["PMC2"])
        failed = [row for row in svc.tasks.rows.values() if row.get("status") == "failed"]
        self.assertEqual(len(failed), 1)


if __name__ == "__main__":
    unittest.main()
