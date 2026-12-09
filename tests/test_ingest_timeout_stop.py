"""BATCH-04: embedding timeout stops the task instead of leaving an orphan worker."""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from services.search.ingest import IngestService


class FakeTasks:
    def __init__(self):
        self.data = {}

    def set(self, task_id, **kwargs):
        self.data.setdefault(task_id, {}).update(kwargs)

    def cancelled(self, task_id):
        return False


class TimeoutTests(unittest.TestCase):
    def test_timeout_stops_after_first_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = IngestService(db_path=Path(tmp) / "x.db", xml_dir=Path(tmp), batch_timeout=0.01)
        svc.tasks = FakeTasks()
        svc.writer = None
        svc._download_batch = mock.Mock(return_value=[{"pmc_id": "PMC1"}])
        svc._write_batch = mock.Mock(return_value=0)
        svc._embed_batch = mock.Mock(side_effect=lambda rows: time.sleep(0.2))
        svc._run("t1", ["PMC1", "PMC2"], 1)
        self.assertEqual(svc.tasks.data["t1"]["status"], "failed")
        self.assertEqual(svc._download_batch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
