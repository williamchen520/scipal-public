"""K4.3: local CLI/Python entrypoint adapter runner."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

from services.runtime.bio_runner import RunRequest
from services.runtime.entrypoint_runner import EntrypointBioRunner, EntrypointConfig
from services.runtime.tool_adapters import build_adapter_runner


FAKE = r"""
import argparse, json
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('--params-file')
args = p.parse_args()
params = json.loads(Path(args.params_file).read_text(encoding='utf-8'))
Path('result.json').write_text(json.dumps({
    'status': 'completed', 'actual': {'params': params}, 'metrics': {'ok': 1},
    'artifact_refs': [{'artifact_id': 'out', 'sha256': 'sha256:' + 'a'*64,
                       'media_type': 'text/plain', 'role': 'output'}],
}), encoding='utf-8')
"""


def request():
    return RunRequest(
        run_id="run_1", workspace_id="ws_1", experiment_id="exp_1",
        tool_id="demo", tool_version="1.0.0", engine_ref="local:demo",
        image_digest="sha256:" + "a" * 64, parameter_set_id="ps_1", parameter_version="v1",
        parameters={"max_genes": 500}, data_class="raw", idempotency_key="idem_1",
        correlation_id="corr_1",
    )


class EntrypointRunnerTest(unittest.TestCase):
    def test_python_entrypoint_runs_and_collects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "demo.py"
            script.write_text(FAKE, encoding="utf-8")
            runner = EntrypointBioRunner(EntrypointConfig(str(script), "python", str(root / "jobs")))
            receipt = runner.submit(request())
            for _ in range(100):
                if runner.status(receipt.runner_job_id).status == "completed":
                    break
                time.sleep(0.05)
            status = runner.status(receipt.runner_job_id)
            result = runner.collect(receipt.runner_job_id)
            self.assertEqual(status.status, "completed")
            self.assertEqual(result.metrics["ok"], 1)
            self.assertEqual(result.actual["params"]["max_genes"], 500)

    def test_cli_command_is_argv_not_shell(self):
        runner = EntrypointBioRunner(EntrypointConfig("CADD.sh", "cli", "jobs"))
        self.assertEqual(runner.command("params.json"), [str(Path("CADD.sh").resolve()), "--params-file", "params.json"])

    def test_factory_selects_nextflow_and_python(self):
        from services.runtime.nextflow_runner import NextflowBioRunner
        nextflow_plan = {"adapter": "nextflow", "entrypoint": "main.nf", "engine_ref": "nextflow:flow/qc@1"}
        python_plan = {"adapter": "python", "entrypoint": "step.py", "engine_ref": "local:demo"}
        self.assertIsInstance(build_adapter_runner(nextflow_plan, job_root="jobs"), NextflowBioRunner)
        self.assertIsInstance(build_adapter_runner(python_plan, job_root="jobs"), EntrypointBioRunner)


if __name__ == "__main__":
    unittest.main()
