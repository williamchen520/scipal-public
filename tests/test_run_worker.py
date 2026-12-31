"""P1-2: durable run worker helpers."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

from services.runtime.hpc_runner import HpcBioRunner, SlurmScheduler, TesScheduler
from services.runtime.operations import OperationRegistry
from services.runtime.run_worker import backoff_seconds, build_request, record_run_parameter_memory
from services.runtime.run_worker import configured_runner
from services.runtime import run_worker
from services.runtime.run_worker import run_once


def row(**overrides):
    data = {
        "run_id": "run_1",
        "workspace_id": "ws_1",
        "experiment_id": "exp_1",
        "tool_id": "rnaseq.qc",
        "tool_version": "1.2.0",
        "engine_ref": "nextflow:nf-core/rnaseq@3.28.0",
        "image_digest": "sha256:" + "a" * 64,
        "parameter_set_id": "ps_1",
        "parameter_version": "v1",
        "planned_json": json.dumps({"parameters": {"qc.min_mapping_rate": 0.6}}),
        "input_artifact_refs": [{"artifact_id": "a1", "sha256": "s1", "media_type": "text/plain", "role": "input"}],
        "data_class": "raw",
        "idempotency_key": "idem_1",
    }
    data.update(overrides)
    return data


class RunWorkerTest(unittest.TestCase):
    def test_complete_records_parameter_memory(self):
        registry = mock.Mock()
        registry.record.side_effect = lambda workspace_id, actor, payload: dict(payload)
        row_data = {
            "workspace_id": "ws_1",
            "run_id": "run_1",
            "experiment_id": "exp_1",
            "tool_id": "scanpy.qc",
            "tool_version": "1.0.0",
            "planned_json": json.dumps({"parameters": {"min_genes": 200, "seed": 0}}),
            "data_asset_ids": ["data_1"],
            "validation_tier": "L1",
        }
        result = SimpleNamespace(
            status="completed",
            artifact_refs=[SimpleNamespace(artifact_id="a1", sha256="s1", role="output")],
        )
        rows = record_run_parameter_memory(row_data, result, registry=registry)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["outcome"], "success")
        self.assertEqual(rows[0]["dataset_id"], "data_1")
        self.assertEqual(rows[0]["conditions"]["run_id"], "run_1")
        registry.record.assert_called()

    def test_build_request_from_row(self):
        request = build_request(row())
        self.assertEqual(request.run_id, "run_1")
        self.assertEqual(request.parameters["qc.min_mapping_rate"], 0.6)
        self.assertEqual(request.image_digest, "sha256:" + "a" * 64)
        self.assertEqual(request.input_artifact_refs[0].artifact_id, "a1")

    def test_planned_json_without_parameters(self):
        request = build_request(row(planned_json=json.dumps({"min_qc": 0.8})))
        self.assertEqual(request.parameters["min_qc"], 0.8)

    def test_idempotency_fallback(self):
        request = build_request(row(idempotency_key="", run_id="run_2"))
        self.assertEqual(request.idempotency_key, "run:run_2")

    def test_backoff_is_bounded(self):
        self.assertEqual(backoff_seconds(1), 5)
        self.assertEqual(backoff_seconds(2), 30)
        self.assertEqual(backoff_seconds(9), 120)

    def test_migration_declares_lease_and_events(self):
        from pathlib import Path
        text = Path("deploy/sql/110_durable_run_worker.sql").read_text(encoding="utf-8")
        for field in ("lease_until", "claimed_by", "experiment_run_events", "idempotency_key"):
            self.assertIn(field, text)

    def test_configured_hpc_slurm(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ,
            {
                "SCIPAL_BIO_RUNNER": "hpc",
                "SCIPAL_HPC_SCHEDULER": "slurm",
                "SCIPAL_BIO_RUNNER_ROOT": tmp,
            },
        ):
            runner = configured_runner()
        self.assertIsInstance(runner, HpcBioRunner)
        self.assertIsInstance(runner.config.scheduler, SlurmScheduler)
        self.assertIsInstance(runner.config.operations, OperationRegistry)
        self.assertEqual(runner.config.actor, "hpc-runner")

    def test_configured_hpc_tes(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ,
            {
                "SCIPAL_BIO_RUNNER": "hpc",
                "SCIPAL_HPC_SCHEDULER": "tes",
                "SCIPAL_HPC_TES_URL": "http://tes.example",
                "SCIPAL_BIO_RUNNER_ROOT": tmp,
            },
        ):
            runner = configured_runner()
        self.assertIsInstance(runner.config.scheduler, TesScheduler)

    def test_configured_hpc_requires_tes_url(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ,
            {
                "SCIPAL_BIO_RUNNER": "hpc",
                "SCIPAL_HPC_SCHEDULER": "tes",
                "SCIPAL_HPC_TES_URL": "",
                "SCIPAL_BIO_RUNNER_ROOT": tmp,
            },
        ):
            with self.assertRaises(RuntimeError):
                configured_runner()

    def test_legacy_release_is_not_submitted_by_worker(self):
        queued = row(attempts=1)
        runner = mock.Mock()
        runner.kind = "fixture"
        with mock.patch.object(run_worker, "requeue_retried_site_jobs"), \
             mock.patch.object(run_worker, "requeue_retried_runs"), \
             mock.patch.object(run_worker, "claim", return_value=queued), \
             mock.patch.object(run_worker, "build_request", return_value=object()), \
             mock.patch.object(run_worker, "ToolRegistry") as tools, \
             mock.patch.object(run_worker, "validate_run_request") as validate, \
             mock.patch.object(run_worker, "retry_or_fail", return_value="queued") as retry:
            tools.return_value.get.return_value = {"release_status": "legacy"}
            result = run_once("worker-1", runner)
        self.assertEqual(result.status, "queued")
        retry.assert_called_once()
        validate.assert_not_called()
        runner.submit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
