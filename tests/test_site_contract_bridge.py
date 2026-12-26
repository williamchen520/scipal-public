"""K4/S4.1: contract binding into signed site job bundles."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from services.runtime.bio_runner import FixtureBioRunner
from services.runtime.code_device_loop import CodeDeviceLoop, CodeDeviceLoopError
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.site_bundle import generate_keypair, verify_bundle
from services.runtime.site_contract_bridge import SiteContractBridgeError, enqueue_contract_run
from services.runtime.site_jobs import SiteJobRegistry
from services.runtime.tool_contracts import contract_hash
from tests.test_site_jobs import FakeStore, request
from tests.test_code_workspaces import FakeStore as CodeStore

CONTRACT_BODY = {
    "tool_id": "flow.qc", "tool_version": "1.0.0", "code_digest": "sha256:" + "a" * 64,
    "params_schema": {"min_reads": {"type": "integer"}}, "critical_parameters": ["min_reads"],
}
CONTRACT = {"contract_id": "tc_1", "contract_hash": contract_hash(CONTRACT_BODY), "status": "approved",
            "contract": CONTRACT_BODY, "tool_id": "flow.qc", "tool_version": "1.0.0"}


class SiteContractBridgeTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.registry = SiteJobRegistry(self.store)
        self.private, self.public = generate_keypair()

    def test_enqueue_signed_bundle_contains_contract(self):
        job = enqueue_contract_run(
            self.registry, workspace_id="ws_1", actor="u1", site_id="site_lab",
            request=request(), contract=CONTRACT, data_assets=[], plan_hash="sha256:" + "b" * 64,
            private_key=self.private,
        )
        bundle = self.store.jobs[job["job_id"]]["bundle"]
        payload = verify_bundle(bundle, self.public)
        self.assertEqual(payload["tool_contract"]["contract_id"], "tc_1")
        self.assertEqual(payload["tool_contract"]["critical_parameters"], ["min_reads"])

    def test_enqueue_rejects_unapproved_contract(self):
        contract = dict(CONTRACT, status="draft")
        with self.assertRaises(SiteContractBridgeError) as ctx:
            enqueue_contract_run(
                self.registry, workspace_id="ws_1", actor="u1", site_id="site_lab",
                request=request(), contract=contract, data_assets=[], plan_hash="sha256:" + "b" * 64,
                private_key=self.private,
            )
        self.assertEqual(ctx.exception.code, "contract_not_approved")

    def test_enqueue_rejects_workspace_mismatch(self):
        with self.assertRaises(SiteContractBridgeError) as ctx:
            enqueue_contract_run(
                self.registry, workspace_id="ws_other", actor="u1", site_id="site_lab",
                request=request(), contract=CONTRACT, data_assets=[], plan_hash="sha256:" + "b" * 64,
                private_key=self.private,
            )
        self.assertEqual(ctx.exception.code, "workspace_mismatch")


class _SiteLookup:
    def __init__(self, site):
        self.site = site

    def get_site(self, workspace_id, site_id):
        if not self.site:
            return None
        if self.site.get("workspace_id") != workspace_id or self.site.get("site_id") != site_id:
            return None
        return self.site


class CodeDeviceLoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.private, self.public = generate_keypair()
        self.code_store = CodeStore()
        self.code = CodeWorkspaceRegistry(self.code_store, root=Path(self.tmp.name) / "code")
        workspace = self.code.create_workspace("ws_1", "u1", {
            "base_snapshot_id": "snap_1", "base_tool_release": "flow.qc@1.0.0",
        })
        derivation = self.code.create_derivation(
            "ws_1", "u1", workspace["code_workspace_id"], {"patch": "x"},
        )
        rows = self.code_store.derivations
        key = ("ws_1", derivation["derivation_id"])
        rows[key]["test_status"] = "passed"
        rows[key]["status"] = "approved"
        rows[key]["tests"] = [{"name": "sandbox", "status": "passed"}]
        self.derivation_id = derivation["derivation_id"]
        self.site = {
            "workspace_id": "ws_1", "site_id": "site_lab", "kind": "instrument_pc",
            "runner_kind": "local", "status": "online",
            "capabilities": {"instrument": "sequencer"},
            "allowed_data_classes": ["raw"], "allowed_tool_ids": ["flow.qc@1.0.0"],
            "data_mounts": [], "egress_policy": "artifact_only",
        }

    def _loop(self, *, auto_complete=True, site=None):
        return CodeDeviceLoop(
            code_workspaces=self.code,
            site_registry=_SiteLookup(self.site if site is None else site),
            private_key=self.private,
            public_key=self.public,
            scratch_root=str(Path(self.tmp.name) / "scratch"),
            runner=FixtureBioRunner(auto_complete=auto_complete),
        )

    def _submit(self, loop, *, request_obj=None):
        return loop.submit(
            workspace_id="ws_1",
            actor="u1",
            site_id="site_lab",
            derivation_id=self.derivation_id,
            request=request_obj or request(),
            contract=CONTRACT,
            data_assets=[],
            plan_hash="sha256:" + "b" * 64,
        )

    def test_registered_device_submits_collects_and_tracks_code(self):
        loop = self._loop()
        execution = self._submit(loop)
        self.assertEqual(execution.site_id, "site_lab")
        self.assertTrue(execution.code_digest.startswith("sha256:"))
        self.assertEqual(loop.status(execution.runner_job_id).status, "completed")
        collected = loop.collect(execution.runner_job_id)
        self.assertEqual(collected.status, "completed")
        self.assertEqual(collected.derivation_id, self.derivation_id)

    def test_missing_or_offline_device_is_rejected(self):
        loop = self._loop(site={})
        with self.assertRaises(CodeDeviceLoopError) as ctx:
            self._submit(loop)
        self.assertEqual(ctx.exception.code, "device_not_registered")
        offline = {**self.site, "status": "offline"}
        loop = self._loop(site=offline)
        with self.assertRaises(CodeDeviceLoopError) as ctx:
            self._submit(loop)
        self.assertEqual(ctx.exception.code, "device_offline")

    def test_cancel_is_visible_in_loop_state(self):
        loop = self._loop(auto_complete=False)
        execution = self._submit(loop)
        cancelled = loop.cancel(execution.runner_job_id)
        self.assertEqual(cancelled.status, "cancelled")

    def test_duplicate_idempotency_key_returns_existing_execution(self):
        loop = self._loop()
        first = self._submit(loop)
        second = self._submit(loop)
        self.assertEqual(first.runner_job_id, second.runner_job_id)
        self.assertTrue(second.duplicate)


if __name__ == "__main__":
    unittest.main()
