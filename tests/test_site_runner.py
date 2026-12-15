"""B2: signed SiteRunner bundles and local security kernel."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.runtime.bio_runner import ArtifactRef, RunRequest, RunnerReceipt, RunnerStatus
from services.runtime.site_bundle import (
    SiteBundleError,
    build_bundle,
    generate_keypair,
    sign_bundle,
    verify_bundle,
)
from services.runtime.site_runner import SiteRunner, SiteRunnerError


class FakeRunner:
    def __init__(self):
        self.requests = []

    def submit(self, request):
        self.requests.append(request)
        return RunnerReceipt(runner_job_id="job_1", status="running")

    def status(self, runner_job_id):
        return RunnerStatus(runner_job_id=runner_job_id, status="running")

    def collect(self, runner_job_id):
        raise AssertionError("not used")

    def cancel(self, runner_job_id):
        return RunnerReceipt(runner_job_id=runner_job_id, status="cancelled")


def request():
    return RunRequest(
        run_id="run_1", workspace_id="ws_1", experiment_id="exp_1",
        tool_id="flow.qc", tool_version="1.0.0", engine_ref="nextflow:flow/qc@1.0.1",
        image_digest="sha256:" + "a" * 64, container_image="registry.example/flow-qc@sha256:" + "a" * 64,
        parameter_set_id="ps_1", parameter_version="v1", parameters={"min_reads": 1000},
        input_artifact_refs=(ArtifactRef(artifact_id="a1", sha256="s1", media_type="text/plain", role="input"),),
        data_class="raw", idempotency_key="idem_1", correlation_id="corr_1",
    )


class SiteRunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.data = root / "data"
        self.data.mkdir()
        self.asset_path = self.data / "run.fcs"
        self.asset_path.write_text("fixture", encoding="utf-8")
        self.private, self.public = generate_keypair()
        self.site = {
            "workspace_id": "ws_1", "site_id": "site_lab", "kind": "instrument_pc",
            "runner_kind": "local", "status": "online",
            "allowed_data_classes": ["raw", "public"], "allowed_tool_ids": ["flow.qc@1.0.0"],
            "data_mounts": [{"mount_id": "raw", "path": str(self.data), "mode": "ro"}],
        }
        self.runner = FakeRunner()
        self.site_runner = SiteRunner(self.site, self.public, root / "scratch", self.runner)

    def tearDown(self):
        self.tmp.cleanup()

    def _bundle(self, **overrides):
        payload = build_bundle(
            request=request(), site_id="site_lab",
            data_assets=[{
                "data_asset_id": "data_1", "site_id": "site_lab", "path": str(self.asset_path),
                "data_class": "raw",
            }],
            plan_hash="sha256:" + "b" * 64,
        )
        payload.update(overrides)
        return sign_bundle(payload, self.private)

    def test_sign_and_verify(self):
        bundle = self._bundle()
        payload = verify_bundle(bundle, self.public)
        self.assertEqual(payload["site_id"], "site_lab")
        self.assertNotIn("bundle_signature", payload)

    def test_tamper_is_rejected(self):
        bundle = self._bundle()
        bundle["site_id"] = "site_other"
        with self.assertRaises(SiteBundleError) as ctx:
            verify_bundle(bundle, self.public)
        self.assertEqual(ctx.exception.code, "bundle_signature_invalid")

    def test_submit_calls_runner_and_writes_audit(self):
        result = self.site_runner.submit(self._bundle())
        self.assertEqual(result["runner_job_id"], "job_1")
        self.assertEqual(result["site_id"], "site_lab")
        self.assertEqual(len(self.runner.requests), 1)
        audit = Path(self.tmp.name) / "scratch" / "site_audit" / "run_1"
        self.assertTrue((audit / "bundle.json").is_file())
        self.assertTrue((audit / "receipt.json").is_file())

    def test_site_mismatch(self):
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle(site_id="site_other"))
        self.assertEqual(ctx.exception.code, "site_mismatch")

    def test_wrong_workspace(self):
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle(workspace_id="ws_other"))
        self.assertEqual(ctx.exception.code, "workspace_mismatch")

    def test_mount_mode_must_be_read_only(self):
        self.site_runner.site["data_mounts"][0]["mode"] = "rw"
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle())
        self.assertEqual(ctx.exception.code, "data_mount_denied")

    def test_data_outside_mount_is_denied(self):
        payload = build_bundle(
            request=request(), site_id="site_lab",
            data_assets=[{
                "data_asset_id": "data_1", "site_id": "site_lab", "path": str(Path(self.tmp.name) / "elsewhere"),
                "data_class": "raw",
            }],
            plan_hash="sha256:" + "b" * 64,
        )
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(sign_bundle(payload, self.private))
        self.assertEqual(ctx.exception.code, "data_mount_denied")

    def test_data_class_denied(self):
        self.site_runner.site["allowed_data_classes"] = ["public"]
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle())
        self.assertEqual(ctx.exception.code, "data_class_denied")

    def test_tool_allowlist(self):
        self.site_runner.site["allowed_tool_ids"] = ["other.qc@1.0.0"]
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle())
        self.assertEqual(ctx.exception.code, "site_allowlist_denied")

    def test_arbitrary_shell_fields_denied(self):
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle(command=["sh", "-c", "id"]))
        self.assertEqual(ctx.exception.code, "shell_escape_denied")

    def test_invalid_plan_hash(self):
        with self.assertRaises(SiteRunnerError) as ctx:
            self.site_runner.verify(self._bundle(plan_hash="bad"))
        self.assertEqual(ctx.exception.code, "invalid_plan_hash")

    def test_status_and_cancel_delegate(self):
        self.assertEqual(self.site_runner.status("job_1").status, "running")
        self.assertEqual(self.site_runner.cancel("job_1").status, "cancelled")


if __name__ == "__main__":
    unittest.main()
