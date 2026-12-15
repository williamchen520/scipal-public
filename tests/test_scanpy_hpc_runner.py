"""S4.0: Scanpy HPC step adapter with a fake scheduler."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from services.runtime.hpc_runner import HpcScheduler
from services.runtime.scanpy_hpc_runner import ScanpyHpcStepRunner
from services.runtime.scanpy_runner import ScanpyRunnerError


FAKE = r"""
import argparse, json
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--step'); parser.add_argument('--input', default=''); parser.add_argument('--data-path', default='')
parser.add_argument('--output'); parser.add_argument('--metrics'); parser.add_argument('--params', default='{}')
args = parser.parse_args()
Path(args.output).write_bytes((args.step + ':hpc').encode())
Path(args.metrics).write_text(json.dumps({'step': args.step, 'after': {'n_obs': 7, 'n_vars': 7}}), encoding='utf-8')
"""


class FakeScheduler(HpcScheduler):
    kind = 'fake'

    def __init__(self, fail=False):
        self.job = None
        self.state = 'queued'
        self.fail = fail
        self.cancelled = []

    def submit(self, job):
        self.job = job
        return 'sched_1'

    def status(self, scheduler_job_id):
        if self.state == 'queued':
            try:
                subprocess.run(self.job['command'], check=True, capture_output=True, text=True)
            except subprocess.CalledProcessError:
                self.state = 'failed'
            else:
                self.state = 'completed'
        return self.state

    def cancel(self, scheduler_job_id):
        self.cancelled.append(scheduler_job_id)


class ScanpyHpcRunnerTest(unittest.TestCase):
    def test_submit_and_collect(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'fake.py'
            script.write_text(FAKE, encoding='utf-8')
            scheduler = FakeScheduler()
            runner = ScanpyHpcStepRunner(
                scheduler=scheduler, job_root=root / 'jobs', python_executable=sys.executable,
                step_script=script, container_image='registry.example/scanpy@sha256:' + 'a' * 64,
            )
            result = runner.execute_step('step_qc', root / 'input.h5ad', {'x': 1}, 'data.h5ad', node_id='qc')
            self.assertEqual(result['metrics']['step'], 'qc')
            self.assertTrue(Path(result['output_path']).exists())
            self.assertEqual(scheduler.job['image'], 'registry.example/scanpy@sha256:' + 'a' * 64)
            self.assertTrue(Path(scheduler.job['script_path']).exists())
            self.assertEqual(scheduler.job['command'][:2], [sys.executable, str(script)])

    def test_failed_scheduler_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'fake.py'
            script.write_text(FAKE, encoding='utf-8')
            scheduler = FakeScheduler(fail=True)
            scheduler.status = lambda job_id: 'failed'
            runner = ScanpyHpcStepRunner(
                scheduler=scheduler, job_root=root / 'jobs', python_executable=sys.executable,
                step_script=script, poll_interval=0,
            )
            with self.assertRaises(ScanpyRunnerError):
                runner.execute_step('step_qc', root / 'input.h5ad', {}, '', node_id='qc')


if __name__ == '__main__':
    unittest.main()
