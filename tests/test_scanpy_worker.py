"""Durable stepwise Scanpy worker tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from services.runtime import scanpy_worker


class ScanpyWorkerTest(unittest.TestCase):
    def test_completed_advance_updates_run_and_event(self):
        conn = mock.MagicMock()
        with mock.patch.object(scanpy_worker, "claim", return_value={
            "run_id": "run_1", "workspace_id": "ws_default",
            "planned_json": {"data_path": "/data/pbmc3k.h5ad"},
        }), mock.patch.object(scanpy_worker, "core_connection", conn), \
             mock.patch.object(scanpy_worker, "ScanpyRunCoordinator") as coordinator:
            coordinator.return_value.advance.return_value = {"status": "completed"}
            result = scanpy_worker.run_once("worker_1")
        self.assertEqual(result["status"], "completed")
        coordinator.assert_called_once()

    def test_awaiting_gate_marks_waiting_human(self):
        conn = mock.MagicMock()
        with mock.patch.object(scanpy_worker, "claim", return_value={
            "run_id": "run_1", "workspace_id": "ws_default",
            "planned_json": {"data_path": "/data/pbmc3k.h5ad"},
        }), mock.patch.object(scanpy_worker, "core_connection", conn), \
             mock.patch.object(scanpy_worker, "ScanpyRunCoordinator") as coordinator:
            coordinator.return_value.advance.return_value = {
                "status": "awaiting_approval", "waiting_for": "step_qc",
            }
            result = scanpy_worker.run_once("worker_1")
        self.assertEqual(result["status"], "waiting_human")
        self.assertEqual(result["waiting_for"], "step_qc")

    def test_missing_data_path_fails_run(self):
        conn = mock.MagicMock()
        with mock.patch.object(scanpy_worker, "claim", return_value={
            "run_id": "run_1", "workspace_id": "ws_default",
            "planned_json": {},
        }), mock.patch.object(scanpy_worker, "core_connection", conn):
            result = scanpy_worker.run_once("worker_1")
        self.assertEqual(result["status"], "failed")
        self.assertIn("data_path", result["error"])


if __name__ == "__main__":
    unittest.main()
