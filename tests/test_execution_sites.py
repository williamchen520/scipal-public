"""B1: execution sites, data assets and locality scheduling."""

from __future__ import annotations

import unittest

from services.runtime.execution_sites import (
    DataAsset,
    ExecutionSite,
    SiteRegistry,
    SiteRegistryError,
    choose_site,
)
from services.runtime.bio_runner import FixtureBioRunner, RunRequest
from services.runtime.execution_backend import (
    BackendCapabilities,
    ExecutionBackendError,
    ExecutionBackendRegistry,
    LocalExecutionBackend,
    NextflowExecutionBackend,
    PeripheralDeviceContract,
)


class FakeStore:
    def __init__(self):
        self.sites = {}
        self.assets = {}

    def save_site(self, site, *, actor):
        self.sites[(site.workspace_id, site.site_id)] = site.to_dict()
        return self.sites[(site.workspace_id, site.site_id)]

    def get_site(self, workspace_id, site_id):
        return self.sites.get((workspace_id, site_id))

    def list_sites(self, workspace_id, kind=""):
        return [v for (ws, _sid), v in self.sites.items() if ws == workspace_id and (not kind or v["kind"] == kind)]

    def save_data_asset(self, asset, *, actor):
        self.assets[(asset.workspace_id, asset.data_asset_id)] = asset.to_dict()
        return self.assets[(asset.workspace_id, asset.data_asset_id)]

    def get_data_asset(self, workspace_id, data_asset_id):
        return self.assets.get((workspace_id, data_asset_id))

    def list_data_assets(self, workspace_id, site_id=""):
        return [v for (ws, _aid), v in self.assets.items() if ws == workspace_id and (not site_id or v["site_id"] == site_id)]


def site_payload(**overrides):
    data = {
        "site_id": "site_lab",
        "kind": "workstation",
        "trust_zone": "lab",
        "runner_kind": "local",
        "status": "online",
        "capabilities": {"cpu": {"cores": 8}, "memory_gb": 32},
        "data_mounts": [{"mount_id": "raw", "path": "D:/raw", "mode": "ro"}],
        "allowed_data_classes": ["raw", "mixed", "public"],
        "allowed_tool_ids": ["flow.qc@1.0.0"],
        "egress_policy": "artifact_only",
    }
    data.update(overrides)
    return data


def asset_payload(**overrides):
    data = {
        "data_asset_id": "data_flow_001",
        "site_id": "site_lab",
        "path": "D:/raw/run_001",
        "data_class": "raw",
        "sha256": "sha256:" + "a" * 64,
        "size_bytes": 100,
        "assay": "flow_cytometry",
        "organism": "human",
    }
    data.update(overrides)
    return data


class ExecutionSiteTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.registry = SiteRegistry(self.store)

    def test_register_site(self):
        row = self.registry.register_site("ws_1", "u1", site_payload())
        self.assertEqual(row["site_id"], "site_lab")
        self.assertEqual(row["capabilities"]["memory_gb"], 32)
        self.assertEqual(self.registry.get_site("ws_1", "site_lab")["kind"], "workstation")
        self.assertEqual(len(self.registry.list_sites("ws_1")), 1)

    def test_site_validation(self):
        with self.assertRaises(SiteRegistryError):
            ExecutionSite(workspace_id="ws", site_id="bad id", kind="workstation", runner_kind="local")
        with self.assertRaises(SiteRegistryError):
            ExecutionSite(workspace_id="ws", site_id="site_ok", kind="phone", runner_kind="local")
        with self.assertRaises(SiteRegistryError):
            ExecutionSite(workspace_id="ws", site_id="site_ok", kind="workstation", runner_kind="local",
                          allowed_data_classes=["secret"])

    def test_data_asset_requires_registered_site(self):
        with self.assertRaises(SiteRegistryError) as ctx:
            self.registry.register_data_asset("ws_1", "u1", asset_payload())
        self.assertEqual(ctx.exception.code, "site_unavailable")
        self.registry.register_site("ws_1", "u1", site_payload())
        row = self.registry.register_data_asset("ws_1", "u1", asset_payload())
        self.assertEqual(row["site_id"], "site_lab")
        self.assertEqual(row["data_class"], "raw")

    def test_require_target_denied_for_other_data_site(self):
        self.registry.register_site("ws_1", "u1", site_payload())
        self.registry.register_site("ws_1", "u1", site_payload(site_id="site_server", kind="server"))
        self.registry.register_data_asset("ws_1", "u1", asset_payload())
        with self.assertRaises(SiteRegistryError) as ctx:
            self.registry.schedule("ws_1", {
                "site_policy": "require", "site_id": "site_server",
                "data_asset_ids": ["data_flow_001"],
            })
        self.assertEqual(ctx.exception.code, "data_locality_denied")

    def test_allow_selects_data_site(self):
        self.registry.register_site("ws_1", "u1", site_payload())
        self.registry.register_site("ws_1", "u1", site_payload(site_id="site_server", kind="server"))
        self.registry.register_data_asset("ws_1", "u1", asset_payload())
        result = self.registry.schedule("ws_1", {
            "site_policy": "allow", "data_asset_ids": ["data_flow_001"],
        })
        self.assertEqual(result["site"]["site_id"], "site_lab")

    def test_prefer_falls_back_to_data_site(self):
        self.registry.register_site("ws_1", "u1", site_payload())
        self.registry.register_site("ws_1", "u1", site_payload(site_id="site_server", kind="server"))
        self.registry.register_data_asset("ws_1", "u1", asset_payload())
        result = self.registry.schedule("ws_1", {
            "site_policy": "prefer", "site_id": "site_server",
            "data_asset_ids": ["data_flow_001"],
        })
        self.assertEqual(result["site"]["site_id"], "site_lab")

    def test_data_class_denied(self):
        self.registry.register_site("ws_1", "u1", site_payload(allowed_data_classes=["public"]))
        self.registry.register_data_asset("ws_1", "u1", asset_payload())
        with self.assertRaises(SiteRegistryError) as ctx:
            self.registry.schedule("ws_1", {"site_policy": "allow", "data_asset_ids": ["data_flow_001"]})
        self.assertEqual(ctx.exception.code, "data_class_denied")

    def test_tool_allowlist_denied(self):
        self.registry.register_site("ws_1", "u1", site_payload(allowed_tool_ids=["flow.qc@1.0.0"]))
        self.registry.register_data_asset("ws_1", "u1", asset_payload())
        with self.assertRaises(SiteRegistryError) as ctx:
            self.registry.schedule("ws_1", {
                "site_policy": "allow", "data_asset_ids": ["data_flow_001"],
                "tool_id": "other.qc@1.0.0",
            })
        self.assertEqual(ctx.exception.code, "site_allowlist_denied")

    def test_offline_site_is_unavailable(self):
        self.registry.register_site("ws_1", "u1", site_payload(status="offline"))
        with self.assertRaises(SiteRegistryError) as ctx:
            self.registry.schedule("ws_1", {"site_policy": "allow"})
        self.assertEqual(ctx.exception.code, "site_unavailable")

    def test_migration_contains_site_and_asset_contracts(self):
        from pathlib import Path
        text = Path("deploy/sql/114_bio_execution_sites.sql").read_text(encoding="utf-8")
        for field in ("execution_sites", "data_assets", "allowed_data_classes", "egress_policy", "sha256"):
            self.assertIn(field, text)


class ExecutionBackendContractTest(unittest.TestCase):
    def _request(self):
        return RunRequest(
            run_id="run_1",
            workspace_id="ws_1",
            experiment_id="exp_1",
            tool_id="tool_1",
            tool_version="1.0.0",
            engine_ref="local:tool_1",
            image_digest="sha256:" + "a" * 64,
            parameter_set_id="ps_1",
            parameter_version="v1",
            idempotency_key="idem_1",
        )

    def test_local_backend_submit_status_collect(self):
        backend = LocalExecutionBackend(FixtureBioRunner(auto_complete=True))
        receipt = backend.submit(self._request())
        self.assertEqual(receipt.status, "queued")
        self.assertEqual(backend.status(receipt.runner_job_id).status, "completed")
        self.assertEqual(backend.collect(receipt.runner_job_id).status, "completed")

    def test_backend_error_classification_and_nextflow_capabilities(self):
        backend = LocalExecutionBackend(FixtureBioRunner(auto_complete=False))
        receipt = backend.submit(self._request())
        with self.assertRaises(ExecutionBackendError) as ctx:
            backend.collect(receipt.runner_job_id)
        self.assertEqual(ctx.exception.code, "not_ready")
        nextflow = NextflowExecutionBackend(object())
        caps = nextflow.capabilities()
        self.assertEqual(caps.kind, "nextflow")
        self.assertTrue(caps.supports({"nextflow": True}))
        self.assertFalse(caps.supports({"gpu": True}))

    def test_registry_resolves_backends_and_reports_missing_capability(self):
        registry = ExecutionBackendRegistry()
        local = LocalExecutionBackend()
        registry.register(local)
        self.assertIs(registry.resolve(runner_kind="local"), local)
        with self.assertRaises(ExecutionBackendError) as ctx:
            registry.resolve(requirements={"device": True})
        self.assertEqual(ctx.exception.code, "no_matching_backend")

    def test_peripheral_device_contract_exposes_registration_and_capabilities(self):
        site = ExecutionSite(
            workspace_id="ws_1",
            site_id="site_lab",
            kind="instrument_pc",
            runner_kind="instrument",
            capabilities={"instrument": "sequencer", "gpu": False},
            allowed_tool_ids=["flow.qc@1.0.0"],
            allowed_data_classes=["raw"],
        )
        contract = PeripheralDeviceContract.from_site(site)
        self.assertEqual(contract.site_id, "site_lab")
        self.assertEqual(contract.runner_kind, "instrument")
        self.assertTrue(contract.supports_tool("flow.qc@1.0.0"))
        self.assertFalse(contract.supports_tool("other@1.0.0"))
        self.assertTrue(contract.accepts_data_class("raw"))
        self.assertFalse(contract.accepts_data_class("public"))
        self.assertEqual(contract.capabilities["instrument"], "sequencer")
        self.assertTrue(contract.requirements()["device"])


if __name__ == "__main__":
    unittest.main()
