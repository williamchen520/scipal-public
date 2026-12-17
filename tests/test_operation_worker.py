"""Operation retry worker helpers."""

from __future__ import annotations

import unittest
from unittest import mock

from services.runtime.operation_worker import requeue_retried_runs, requeue_retried_site_jobs
from services.runtime.run_worker import run_once


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class _Connection:
    def __init__(self):
        self.calls = []
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return _Result([{"run_id": "run_1"}])

    def commit(self):
        self.committed = True


class OperationWorkerTest(unittest.TestCase):
    def test_requeue_retried_runs(self):
        connection = _Connection()
        with mock.patch("services.runtime.operation_worker.core_connection", return_value=connection):
            count = requeue_retried_runs(limit=5)
        self.assertEqual(count, 1)
        self.assertTrue(connection.committed)
        sql, params = connection.calls[0]
        normalized = " ".join(sql.split())
        self.assertIn("runtime_operations", normalized)
        self.assertIn("experiment_runs", normalized)
        self.assertIn("o.status = 'requested'", normalized)
        self.assertIn("r.status = 'failed'", normalized)
        self.assertIn("idempotency_key NOT LIKE 'site:%'", normalized)
        self.assertIn("status = 'queued'", normalized)
        self.assertIn("runner_job_id = NULL", normalized)
        self.assertEqual(params, (5,))

    def test_run_once_consumes_retries_only_for_hpc(self):
        class Hpc:
            kind = "hpc"

        class Other:
            kind = "nextflow"

        with mock.patch("services.runtime.run_worker.requeue_retried_site_jobs") as site_requeue, \
             mock.patch("services.runtime.run_worker.requeue_retried_runs") as requeue, \
             mock.patch("services.runtime.run_worker.claim", return_value=None):
            self.assertIsNone(run_once("worker", Hpc()))
            self.assertEqual(requeue.call_count, 1)
            self.assertIsNone(run_once("worker", Other()))
            self.assertEqual(requeue.call_count, 1)
            self.assertEqual(site_requeue.call_count, 2)

    def test_requeue_retried_site_jobs(self):
        connection = _Connection()
        with mock.patch("services.runtime.operation_worker.core_connection", return_value=connection):
            count = requeue_retried_site_jobs(limit=7, min_age_seconds=9)
        self.assertEqual(count, 1)
        sql, params = connection.calls[0]
        normalized = " ".join(sql.split())
        self.assertIn("site_jobs", normalized)
        self.assertIn("runtime_operations", normalized)
        self.assertIn("o.status = 'requested'", normalized)
        self.assertIn("o.idempotency_key LIKE 'site:%'", normalized)
        self.assertIn("sj.status = 'failed'", normalized)
        self.assertIn("substring(o.idempotency_key from 6)", normalized)
        self.assertIn("status = 'queued'", normalized)
        self.assertEqual(params, (9, 7))


if __name__ == "__main__":
    unittest.main()
