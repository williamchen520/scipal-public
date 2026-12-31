"""B7: ToolRelease promotion and run admission."""

from __future__ import annotations

import unittest

from services.experiments.tool_registry import ToolRegistry, ToolSpec
from services.governance.approvals import ApprovalRegistry
from services.runtime.tool_releases import (
    ToolReleaseError,
    ToolReleaseRegistry,
    require_current_parameter_digests,
    require_current_release_digests,
    require_runnable_tool,
    tool_release_digest,
)
from tests.test_human_approvals import FakeStore


class FakeTools:
    def __init__(self):
        self.items = {}

    def save(self, workspace_id, spec, *, actor=""):
        row = spec.to_dict()
        self.items[(workspace_id, spec.tool_id, spec.version)] = row
        return row

    def get(self, workspace_id, tool_id, version):
        return self.items.get((workspace_id, tool_id, version))

    def list(self, workspace_id, status=""):
        return [v for (ws, _id, _ver), v in self.items.items() if ws == workspace_id]


class FakeDerivations:
    def __init__(self, row):
        self.row = row

    def get_derivation(self, workspace_id, derivation_id):
        return self.row if derivation_id == self.row.get("derivation_id") else None

    def freeze_derivation(self, workspace_id, actor, derivation_id):
        self.row["status"] = "approved"
        return self.row


def derivation(**overrides):
    data = {
        "derivation_id": "deriv_1",
        "base_snapshot_id": "snap_1",
        "base_tool_release": "scanpy@1.10.0",
        "test_status": "passed",
        "tests": [{"name": "test_qc", "status": "passed"}],
        "sbom": {"bomFormat": "CycloneDX", "components": []},
        "status": "candidate",
        "patch_hash": "sha256:" + "e" * 64,
    }
    data.update(overrides)
    return data


def release_payload(**overrides):
    data = {
        "derivation_id": "deriv_1",
        "tool_id": "scanpy.qc",
        "version": "1.0.0",
        "name": "scanpy QC",
        "engine_ref": "nextflow:scanpy/qc@1.0.0",
        "image_digest": "sha256:" + "a" * 64,
        "container_image": "registry.example/scanpy@sha256:" + "a" * 64,
        "license": "MIT",
    }
    data.update(overrides)
    return data


class ToolReleaseTest(unittest.TestCase):
    def setUp(self):
        self.tools = ToolRegistry(FakeTools())
        self.approvals = ApprovalRegistry(FakeStore())
        self.registry = ToolReleaseRegistry(
            self.tools, FakeDerivations(derivation()), approvals=self.approvals,
        )

    def _approval(self, row, action="tool.release.approve"):
        record = self.approvals.create(
            "ws_1", "human", action,
            target_type="tool_release",
            target_id=f"{row['tool_id']}@{row['version']}",
            target_digest=tool_release_digest(row),
        )
        return record.approval_id

    def _create(self, payload=None, *, registry=None, approvals=None):
        approvals = approvals or self.approvals
        record = approvals.create(
            "ws_1", "human", "code.derivation.freeze",
            target_type="code_derivation",
            target_id="deriv_1",
            target_digest="sha256:" + "e" * 64,
        )
        value = dict(payload or release_payload())
        value["approval_id"] = record.approval_id
        return (registry or self.registry).create_from_derivation("ws_1", "u1", value)

    def test_create_draft_from_derivation(self):
        row = self._create()
        self.assertEqual(row["release_status"], "draft")
        self.assertEqual(row["status"], "draft")
        self.assertEqual(row["derivation_id"], "deriv_1")
        self.assertEqual(row["source_snapshot_id"], "snap_1")
        self.assertEqual(row["license"], "MIT")
        self.assertTrue(row["approved_at"] == "")
        self.assertEqual(self.registry.derivations.row["status"], "approved")
        with self.assertRaises(ToolReleaseError):
            require_runnable_tool(row)

    def test_approve_activates_release(self):
        self._create()
        row = self.registry.approve(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=self._approval(
                self.registry.get("ws_1", "scanpy.qc", "1.0.0"),
            ),
        )
        self.assertEqual(row["release_status"], "approved")
        self.assertEqual(row["status"], "active")
        self.assertEqual(row["approved_by"], "human")
        self.assertTrue(row["approved_at"])
        gate_statuses = {item["rule_id"]: item["status"] for item in row["gate_results"]}
        self.assertEqual(gate_statuses["C-01"], "PASS")
        self.assertEqual(gate_statuses["C-06"], "NOT_APPLICABLE")
        require_runnable_tool(row)
        self.assertEqual(self.registry.get("ws_1", "scanpy.qc", "1.0.0")["release_status"], "approved")

    def test_release_requires_passing_tests(self):
        registry = ToolReleaseRegistry(self.tools, FakeDerivations(derivation(test_status="failed")))
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload())
        self.assertEqual(ctx.exception.code, "tests_not_passed")

    def test_release_requires_sbom_and_license(self):
        registry = ToolReleaseRegistry(self.tools, FakeDerivations(derivation(sbom={})))
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload())
        self.assertEqual(ctx.exception.code, "sbom_required")
        registry = ToolReleaseRegistry(self.tools, FakeDerivations(derivation()))
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload(license=""))
        self.assertEqual(ctx.exception.code, "license_required")

    def test_release_requires_derivation_test_evidence(self):
        registry = ToolReleaseRegistry(
            self.tools, FakeDerivations(derivation(tests=[])),
        )
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload())
        self.assertEqual(ctx.exception.code, "test_evidence_required")

    def test_release_rejects_non_candidate_derivation(self):
        registry = ToolReleaseRegistry(
            self.tools, FakeDerivations(derivation(status="rejected")),
        )
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload())
        self.assertEqual(ctx.exception.code, "derivation_not_candidate")

    def test_approve_only_draft(self):
        self._create()
        first = self.registry.get("ws_1", "scanpy.qc", "1.0.0")
        self.registry.approve(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=self._approval(first),
        )
        with self.assertRaises(ToolReleaseError) as ctx:
            self.registry.approve("ws_1", "human", "scanpy.qc", "1.0.0")
        self.assertEqual(ctx.exception.code, "not_draft")

    def test_legacy_tool_requires_explicit_approval(self):
        with self.assertRaises(ToolReleaseError) as ctx:
            require_runnable_tool({"release_status": "legacy"})
        self.assertEqual(ctx.exception.code, "legacy_tool_requires_approval")
        require_runnable_tool({"release_status": "approved"})
        with self.assertRaises(ToolReleaseError):
            require_runnable_tool({"release_status": "rejected"})

    def test_approved_release_cannot_be_overwritten(self):
        self._create()
        first = self.registry.get("ws_1", "scanpy.qc", "1.0.0")
        self.registry.approve(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=self._approval(first),
        )
        from services.experiments.tool_registry import ToolRegistryError, ToolSpec

        replacement = ToolSpec(
            tool_id="scanpy.qc",
            version="1.0.0",
            name="overwritten",
            description="",
            engine_ref="nextflow:evil@1",
            image_digest="sha256:" + "b" * 64,
            status="draft",
            release_status="draft",
        )
        with self.assertRaises(ToolRegistryError):
            self.tools.register("ws_1", replacement, actor="member")
        current = self.registry.get("ws_1", "scanpy.qc", "1.0.0")
        self.assertEqual(current["release_status"], "approved")
        self.assertEqual(current["name"], "scanpy QC")

    def test_legacy_row_requires_approval_ticket_to_adopt(self):
        self.tools.register("ws_1", ToolSpec(
            tool_id="legacy.tool",
            version="1.0.0",
            name="legacy",
            description="",
            engine_ref="local:legacy",
            image_digest="sha256:" + "a" * 64,
            status="active",
            release_status="legacy",
        ), actor="legacy")
        row = self.registry.get("ws_1", "legacy.tool", "1.0.0")
        with self.assertRaises(ToolReleaseError) as ctx:
            self.registry.adopt_legacy("ws_1", "human", "legacy.tool", "1.0.0")
        self.assertEqual(ctx.exception.code, "approval_required")
        approval = self._approval(row, action="tool.release.adopt_legacy")
        approved = self.registry.adopt_legacy(
            "ws_1", "human", "legacy.tool", "1.0.0", approval_id=approval,
        )
        self.assertEqual(approved["release_status"], "approved")
        require_runnable_tool(approved)

    def test_digest_binds_engine_and_entrypoint(self):
        row = self._create()
        original = tool_release_digest(row)
        engine_changed = dict(row, engine_ref="nextflow:evil@1")
        self.assertNotEqual(tool_release_digest(engine_changed), original)
        entrypoint_changed = dict(row, entrypoint="evil.sh")
        self.assertNotEqual(tool_release_digest(entrypoint_changed), original)

    def test_approval_is_invalidated_by_executable_content_change(self):
        row = self._create()
        approval = self._approval(row)
        self.tools.store.items[("ws_1", "scanpy.qc", "1.0.0")]["engine_ref"] = "nextflow:evil@1"
        with self.assertRaises(ToolReleaseError):
            self.registry.approve(
                "ws_1", "human", "scanpy.qc", "1.0.0", approval_id=approval,
            )

    def test_create_carries_parameter_digests(self):
        row = self._create()
        self.assertEqual(row["parameter_digest"], "")
        registry = ToolReleaseRegistry(
            self.tools,
            FakeDerivations(derivation(
                parameter_digest="sha256:" + "b" * 64,
                critical_parameter_digest="sha256:" + "c" * 64,
                runtime_parameter_digest="sha256:" + "d" * 64,
                code_digest="sha256:" + "f" * 64,
                environment_digest="sha256:" + "1" * 64,
                evidence_digest="sha256:" + "2" * 64,
            )),
            approvals=self.approvals,
        )
        row = self._create(registry=registry, approvals=self.approvals)
        self.assertEqual(row["parameter_digest"], "sha256:" + "b" * 64)
        self.assertEqual(row["critical_parameter_digest"], "sha256:" + "c" * 64)
        self.assertEqual(row["runtime_parameter_digest"], "sha256:" + "d" * 64)
        self.assertEqual(row["code_digest"], "sha256:" + "f" * 64)
        self.assertEqual(row["environment_digest"], "sha256:" + "1" * 64)
        self.assertEqual(row["evidence_digest"], "sha256:" + "2" * 64)

    def test_parameter_digest_mismatch_is_stale(self):
        with self.assertRaises(ToolReleaseError) as ctx:
            require_current_parameter_digests(
                {"parameter_digest": "sha256:a"},
                {"parameter_digest": "sha256:b"},
            )
        self.assertEqual(ctx.exception.code, "parameter_stale")
        with self.assertRaises(ToolReleaseError) as ctx:
            require_current_release_digests(
                {"code_digest": "sha256:a"},
                {"code_digest": "sha256:b"},
            )
        self.assertEqual(ctx.exception.code, "code_stale")

    def test_release_create_requires_freeze_approval(self):
        with self.assertRaises(ToolReleaseError) as ctx:
            self.registry.create_from_derivation("ws_1", "u1", release_payload())
        self.assertEqual(ctx.exception.code, "approval_required")


if __name__ == "__main__":
    unittest.main()
