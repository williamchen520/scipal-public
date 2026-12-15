"""S4.1: signed site bundle -> outbound client -> Scanpy HPC step."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from services.runtime.bio_runner import ArtifactRef, RunRequest
from services.runtime.scanpy_hpc_runner import ScanpyHpcStepRunner
from services.runtime.scanpy_step_site_runner import ScanpyStepSiteRunner
from services.runtime.site_bundle import generate_keypair
from services.runtime.site_contract_bridge import build_signed_contract_bundle
from services.runtime.site_runner_client import SiteRunnerClient
from services.runtime.tool_contracts import contract_hash
from tests.test_scanpy_hpc_runner import FAKE, FakeScheduler


def contract():
    body = {
        "tool_id": "scanpy.step", "tool_version": "1.0.0", "code_digest": "sha256:" + "a" * 64,
        "params_schema": {"step_id": {"type": "string"}}, "critical_parameters": ["step_id"],
    }
    return {"contract_id": "tc_step", "contract_hash": contract_hash(body), "status": "approved",
            "contract": body, "tool_id": "scanpy.step", "tool_version": "1.0.0"}


class ScanpyStepSiteRunnerTest(unittest.TestCase):
    def test_signed_bundle_runs_scanpy_step_on_outbound_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "fake.py"
            script.write_text(FAKE, encoding="utf-8")
            data = root / "data"
            data.mkdir()
            input_path = data / "input.h5ad"
            input_path.write_text("input", encoding="utf-8")
            step_runner = ScanpyHpcStepRunner(
                scheduler=FakeScheduler(), job_root=root / "jobs", python_executable=sys.executable,
                step_script=script, poll_interval=0,
            )
            site_runner = ScanpyStepSiteRunner(step_runner, allowed_input_roots=(data,))
            request = RunRequest(
                run_id="run_step_1", workspace_id="ws_1", experiment_id="exp_1",
                tool_id="scanpy.step", tool_version="1.0.0", engine_ref="local:scanpy",
                image_digest="sha256:" + "a" * 64, parameter_set_id="ps_1", parameter_version="v1",
                parameters={"step_id": "step_qc", "input_path": str(input_path), "node_id": "qc",
                            "data_path": str(data), "step_params": {"max_genes": 500}},
                input_artifact_refs=(ArtifactRef(artifact_id="a1", sha256="s1", media_type="application/x-h5ad", role="input"),),
                data_class="raw", idempotency_key="idem_step_1", correlation_id="corr_step_1",
            )
            private, public = generate_keypair()
            bundle = build_signed_contract_bundle(
                request=request, contract=contract(), site_id="site_lab",
                data_assets=[{"data_asset_id": "data_1", "site_id": "site_lab", "path": str(input_path), "data_class": "raw"}],
                plan_hash="sha256:" + "b" * 64, private_key=private,
            )
            site = {"workspace_id": "ws_1", "site_id": "site_lab", "status": "online",
                    "allowed_data_classes": ["raw"], "allowed_tool_ids": ["scanpy.step@1.0.0"],
                    "data_mounts": [{"path": str(data), "mode": "ro"}]}
            def fake_post(path, payload):
                if path.endswith("/claim"):
                    return {"job": {"job_id": "job_1", "bundle": bundle}}
                return {"job": {"job_id": "job_1", "status": "completed"}}
            client = SiteRunnerClient(
                base_url="http://scipal", token="srt_test", site=site, public_key=public,
                scratch_root=str(root / "scratch"), runner=site_runner, post=fake_post,
            )
            result = client.claim_once()
            self.assertEqual(result["result"]["status"], "completed")
            self.assertEqual(result["result"]["metrics"]["step"], "qc")

    def test_step_runner_requires_step_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "fake.py"; script.write_text(FAKE, encoding="utf-8")
            step_runner = ScanpyHpcStepRunner(
                scheduler=FakeScheduler(), job_root=root / "jobs", python_executable=sys.executable,
                step_script=script, poll_interval=0,
            )
            runner = ScanpyStepSiteRunner(step_runner)
            request = RunRequest(
                run_id="run_step_2", workspace_id="ws_1", experiment_id="exp_1",
                tool_id="scanpy.step", tool_version="1.0.0", engine_ref="local:scanpy",
                image_digest="sha256:" + "a" * 64, parameter_set_id="ps_1", parameter_version="v1",
                parameters={}, data_class="raw", idempotency_key="idem_step_2", correlation_id="corr_step_2",
            )
            from services.runtime.bio_runner import RunContractError
            with self.assertRaises(RunContractError):
                runner.submit(request)


if __name__ == "__main__":
    unittest.main()
