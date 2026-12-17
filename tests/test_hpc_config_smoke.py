"""HPC configuration smoke and TES name lookup."""

from __future__ import annotations

import tempfile
import unittest
from unittest import mock

from scripts.hpc_config_smoke import check_hpc_config
from services.runtime.hpc_runner import (
    HpcBioRunner,
    HpcConfig,
    SlurmScheduler,
    TesScheduler,
)
from services.runtime.operations import OperationRegistry


class HpcConfigSmokeTest(unittest.TestCase):
    def test_slurm_config_smoke(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch(
            "scripts.hpc_config_smoke.shutil.which", return_value="/usr/bin/slurm"
        ):
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp,
                scheduler=SlurmScheduler(),
                operations=OperationRegistry(),
            ))
            report = check_hpc_config(runner)
        self.assertTrue(report["ok"])
        self.assertEqual(report["scheduler"], "slurm")
        self.assertTrue(all(item["ok"] for item in report["checks"]))

    def test_slurm_smoke_reports_missing_binary(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch(
            "scripts.hpc_config_smoke.shutil.which", return_value=None
        ):
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp,
                scheduler=SlurmScheduler(),
                operations=OperationRegistry(),
            ))
            report = check_hpc_config(runner)
        self.assertFalse(report["ok"])
        missing = [item for item in report["checks"] if not item["ok"]]
        self.assertGreaterEqual(len(missing), 4)

    def test_tes_config_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp,
                scheduler=TesScheduler("http://tes.example"),
                operations=OperationRegistry(),
            ))
            report = check_hpc_config(runner)
        self.assertTrue(report["ok"])
        self.assertEqual(report["scheduler"], "tes")

    def test_non_hpc_runner_is_not_ok(self):
        report = check_hpc_config(object())
        self.assertFalse(report["ok"])
        self.assertEqual(report["checks"][0]["name"], "runner_kind")

    def test_tes_find_by_name(self):
        scheduler = TesScheduler(
            "http://tes.example",
            get=lambda path: {"tasks": [
                {"id": "task_1", "name": "hpc_other"},
                {"id": "task_2", "name": "hpc_target"},
            ]},
        )
        self.assertEqual(scheduler.find("hpc_target"), "task_2")
        self.assertIsNone(scheduler.find("missing"))


if __name__ == "__main__":
    unittest.main()
