"""B2b: site job queue, leases, tokens, and outbound claim client."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.runtime.bio_runner import RunnerReceipt, RunnerStatus, RunResult
from services.runtime.site_bundle import build_bundle, generate_keypair, sign_bundle
from services.runtime.site_jobs import SiteJobError, SiteJobRegistry, token_hash
from services.runtime.site_runner_client import SiteRunnerClient


class FakeStore:
    def __init__(self):
        self.tokens = {}
        self.jobs = {}

    def issue_token(self, workspace_id, site_id, token_digest, actor):
        row = {"token_hash": token_digest, "workspace_id": workspace_id, "site_id": site_id, "created_by": actor}
        self.tokens[token_digest] = row
        return row

    def site_for_token(self, token_digest):
        return self.tokens.get(token_digest)

    def enqueue(self, job, actor):
        row = {"job_id": job["job_id"], "workspace_id": job["workspace_id"], "site_id": job["site_id"],
               "status": "queued", "attempt": 0, "bundle": job["bundle"], "created_by": actor}
        self.jobs[job["job_id"]] = row
        return row

    def claim(self, workspace_id, site_id, lease_seconds):
        for row in self.jobs.values():
            if row["workspace_id"] == workspace_id and row["site_id"] == site_id and row["status"] == "queued":
                row["status"] = "running"; row["attempt"] += 1
                return row
        return None

    def complete(self, job_id, result):
        row = self.jobs.get(job_id)
        if row is None:
            return None
        row["status"] = str(result.get("status") or "failed")
        row["result"] = result
        return row

    def get(self, workspace_id, job_id):
        row = self.jobs.get(job_id)
        return row if row and row["workspace_id"] == workspace_id else None

    def find_by_idempotency(self, workspace_id, idempotency_key):
        for row in self.jobs.values():
            if row["workspace_id"] != workspace_id:
                continue
            request = (row.get("bundle") or {}).get("run_request") or {}
            if request.get("idempotency_key") == idempotency_key:
                return row
        return None


class FakeOperationRegistry:
    def __init__(self):
        self.operations = {}

    def create_or_get(self, workspace_id, actor, payload):
        key = payload["idempotency_key"]
        if key not in self.operations:
            self.operations[key] = {
                "operation_id": "op_site_1",
                "status": "requested",
                "receipt_json": {},
                "idempotency_key": key,
            }
        return {"operation": self.operations[key], "created": True}

    def mark(self, workspace_id, operation_id, status, *, receipt=None, external_operation_id=""):
        operation = next(item for item in self.operations.values()
                         if item["operation_id"] == operation_id)
        operation["status"] = status
        if receipt is not None:
            operation["receipt_json"] = receipt
            operation["external_operation_id"] = external_operation_id
        return operation


def request():
    from services.runtime.bio_runner import ArtifactRef, RunRequest
    return RunRequest(
        run_id="run_1", workspace_id="ws_1", experiment_id="exp_1",
        tool_id="flow.qc", tool_version="1.0.0", engine_ref="nextflow:flow/qc@1.0.1",
        image_digest="sha256:" + "a" * 64, container_image="registry.example/flow-qc@sha256:" + "a" * 64,
        parameter_set_id="ps_1", parameter_version="v1", parameters={"min_reads": 1000},
        input_artifact_refs=(ArtifactRef(artifact_id="a1", sha256="s1", media_type="text/plain", role="input"),),
        data_class="raw", idempotency_key="idem_1", correlation_id="corr_1",
    )


def signed_bundle(private_key, site_id="site_lab", workspace_id="ws_1"):
    payload = build_bundle(
        request=request(), site_id=site_id, data_assets=[], plan_hash="sha256:" + "b" * 64,
    )
    payload["workspace_id"] = workspace_id
    return sign_bundle(payload, private_key)


class FakeQcRunner:
    def submit(self, request):
        self.request = request
        return RunnerReceipt(runner_job_id="job_qc_1", status="running")

    def status(self, runner_job_id):
        return RunnerStatus(runner_job_id=runner_job_id, status="completed")

    def collect(self, runner_job_id):
        return RunResult(runner_job_id=runner_job_id, status="completed", actual={"qc": "ok"},
                         metrics={"mapping_rate": 0.91})

    def cancel(self, runner_job_id):
        return RunnerReceipt(runner_job_id=runner_job_id, status="cancelled")


class SiteJobTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.registry = SiteJobRegistry(self.store)
        self.private, self.public = generate_keypair()
        self.bundle = signed_bundle(self.private)

    def test_token_and_claim(self):
        issued = self.registry.issue_token("ws_1", "site_lab", "u1")
        self.assertTrue(issued["token"].startswith("srt_"))
        self.assertEqual(self.store.tokens[token_hash(issued["token"])]["site_id"], "site_lab")
        self.registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        job = self.registry.claim(issued["token"])
        self.assertEqual(job["status"], "running")
        self.assertIsNone(self.registry.claim(issued["token"]))

    def test_invalid_token(self):
        with self.assertRaises(SiteJobError) as ctx:
            self.registry.claim("srt_bad")
        self.assertEqual(ctx.exception.code, "invalid_site_token")

    def test_enqueue_requires_signature_and_site(self):
        with self.assertRaises(SiteJobError) as ctx:
            self.registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": {"site_id": "site_lab", "workspace_id": "ws_1", "plan_hash": "sha256:" + "b" * 64}})
        self.assertEqual(ctx.exception.code, "bundle_signature_missing")
        with self.assertRaises(SiteJobError) as ctx:
            self.registry.enqueue("ws_1", "u1", {"site_id": "other", "bundle": self.bundle})
        self.assertEqual(ctx.exception.code, "site_mismatch")

    def test_enqueue_rejects_shell(self):
        bad = dict(self.bundle, command=["id"])
        with self.assertRaises(SiteJobError) as ctx:
            self.registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": bad})
        self.assertEqual(ctx.exception.code, "shell_escape_denied")

    def test_complete_checks_site_and_records_result(self):
        issued = self.registry.issue_token("ws_1", "site_lab", "u1")
        job = self.registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        self.registry.claim(issued["token"])
        done = self.registry.complete(issued["token"], job["job_id"], {"status": "completed", "metrics": {"mapping_rate": 0.9}})
        self.assertEqual(done["status"], "completed")
        self.assertEqual(done["result"]["metrics"]["mapping_rate"], 0.9)

    def test_outbound_client_claims_executes_and_completes(self):
        calls = []
        def fake_post(path, payload):
            calls.append((path, payload))
            if path.endswith("/claim"):
                return {"job": {"job_id": "job_1", "bundle": self.bundle}}
            return {"job": {"job_id": "job_1", "status": "completed"}}
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"; data.mkdir(); (data / "run.fcs").write_text("x", encoding="utf-8")
            site = {"site_id": "site_lab", "workspace_id": "ws_1", "status": "online",
                    "allowed_data_classes": ["raw"], "allowed_tool_ids": ["flow.qc@1.0.0"],
                    "data_mounts": [{"path": str(data), "mode": "ro"}]}
            client = SiteRunnerClient(
                base_url="http://scipal", token="srt_test", site=site, public_key=self.public,
                scratch_root=str(Path(tmp) / "scratch"), runner=FakeQcRunner(), post=fake_post,
            )
            result = client.claim_once()
        self.assertEqual(result["job_id"], "job_1")
        self.assertEqual(result["result"]["metrics"]["mapping_rate"], 0.91)
        self.assertTrue(any(path.endswith("/complete") for path, _ in calls))

    def test_migration_contains_queue_contract(self):
        text = Path("deploy/sql/115_bio_site_jobs.sql").read_text(encoding="utf-8")
        for field in ("site_jobs", "site_runner_tokens", "lease_until", "bundle_json", "attempt"):
            self.assertIn(field, text)

    def test_enqueue_operation_is_idempotent(self):
        operations = FakeOperationRegistry()
        registry = SiteJobRegistry(self.store, operations=operations)
        first = registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        second = registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        self.assertEqual(first["job_id"], second["job_id"])
        self.assertEqual(len(self.store.jobs), 1)
        operation = operations.operations["site:idem_1"]
        self.assertEqual(operation["status"], "committed")
        self.assertEqual(operation["receipt_json"]["site_job_id"], first["job_id"])

    def test_unknown_operation_reconciles_existing_site_job(self):
        job = {
            "job_id": "sitejob_existing",
            "workspace_id": "ws_1",
            "site_id": "site_lab",
            "bundle": self.bundle,
        }
        self.store.enqueue(job, "u1")
        operations = FakeOperationRegistry()
        operations.operations["site:idem_1"] = {
            "operation_id": "op_site_1",
            "status": "unknown_outcome",
            "receipt_json": {},
            "idempotency_key": "site:idem_1",
        }
        registry = SiteJobRegistry(self.store, operations=operations)
        row = registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        self.assertEqual(row["job_id"], "sitejob_existing")
        self.assertEqual(operations.operations["site:idem_1"]["status"], "committed")
        self.assertEqual(
            operations.operations["site:idem_1"]["receipt_json"]["site_job_id"],
            "sitejob_existing",
        )

    def test_unknown_operation_without_site_job_stays_unknown(self):
        operations = FakeOperationRegistry()
        operations.operations["site:idem_1"] = {
            "operation_id": "op_site_1",
            "status": "unknown_outcome",
            "receipt_json": {},
            "idempotency_key": "site:idem_1",
        }
        registry = SiteJobRegistry(self.store, operations=operations)
        with self.assertRaises(SiteJobError) as ctx:
            registry.enqueue("ws_1", "u1", {"site_id": "site_lab", "bundle": self.bundle})
        self.assertEqual(ctx.exception.code, "unknown_outcome")
        self.assertEqual(operations.operations["site:idem_1"]["status"], "unknown_outcome")

    def test_migration_contains_idempotency_index(self):
        text = Path("deploy/sql/130_site_jobs_idempotency_index.sql").read_text(encoding="utf-8")
        self.assertIn("idx_site_jobs_idempotency", text)
        self.assertIn("bundle_json", text)
        self.assertIn("idempotency_key", text)


if __name__ == "__main__":
    unittest.main()
