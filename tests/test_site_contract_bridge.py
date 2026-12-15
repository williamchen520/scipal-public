"""K4/S4.1: contract binding into signed site job bundles."""

from __future__ import annotations

import unittest

from services.runtime.site_bundle import generate_keypair, verify_bundle
from services.runtime.site_contract_bridge import SiteContractBridgeError, enqueue_contract_run
from services.runtime.site_jobs import SiteJobRegistry
from services.runtime.tool_contracts import contract_hash
from tests.test_site_jobs import FakeStore, request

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


if __name__ == "__main__":
    unittest.main()
