"""K3: frozen contract parameters and release admission."""

from __future__ import annotations

import unittest

from services.experiments.tool_registry import ToolRegistry
from services.governance.approvals import ApprovalRegistry
from services.runtime.tool_contracts import ToolContractError, ToolContractRegistry
from services.runtime.tool_releases import (
    ToolReleaseError, ToolReleaseRegistry, tool_release_digest,
)
from tests.test_human_approvals import FakeStore
from tests.test_tool_releases import FakeDerivations, FakeTools, derivation, release_payload


CONTRACT = {
    "contract_id": "tc_1", "contract_hash": "sha256:abc", "status": "approved",
    "contract": {
        "params_schema": {"max_genes": {"type": "integer", "minimum": 1, "maximum": 10000}},
        "critical_parameters": ["max_genes"],
    },
}


class FakeContracts:
    def __init__(self, contract):
        self.contract = contract

    def get(self, workspace_id, contract_id):
        return self.contract if workspace_id and contract_id == self.contract.get("contract_id") else None


class FakeContractRegistry(ToolContractRegistry):
    def __init__(self, contract):
        self.contract = contract

    def get(self, workspace_id, contract_id):
        return self.contract


class ToolContractReuseTest(unittest.TestCase):
    def test_validate_parameters(self):
        registry = ToolContractRegistry()
        self.assertEqual(registry.validate_parameters(CONTRACT, {"max_genes": 500}), ["max_genes"])
        with self.assertRaises(ToolContractError) as ctx:
            registry.validate_parameters(CONTRACT, {"unknown": 1})
        self.assertEqual(ctx.exception.code, "unknown_parameter")
        with self.assertRaises(ToolContractError):
            registry.validate_parameters(CONTRACT, {"max_genes": "500"})
        with self.assertRaises(ToolContractError):
            registry.validate_parameters(CONTRACT, {"max_genes": 0})

    def test_resolve_for_run_uses_approved_hash_and_never_inspector(self):
        registry = FakeContractRegistry(CONTRACT)
        tool = {"contract_id": "tc_1", "contract_hash": "sha256:abc"}
        resolved = registry.resolve_for_run("ws_1", tool, {"max_genes": 500})
        self.assertEqual(resolved["contract_id"], "tc_1")
        with self.assertRaises(ToolContractError) as ctx:
            registry.resolve_for_run("ws_1", {**tool, "contract_hash": "sha256:wrong"}, {"max_genes": 500})
        self.assertEqual(ctx.exception.code, "contract_hash_mismatch")
        self.assertIsNone(registry.resolve_for_run("ws_1", {"tool_id": "legacy"}, {}))

    def test_release_requires_approved_contract_when_bound(self):
        tools = FakeTools()
        approvals = ApprovalRegistry(FakeStore())
        registry = ToolReleaseRegistry(
            ToolRegistry(tools), FakeDerivations(derivation()),
            contracts=FakeContracts(CONTRACT), approvals=approvals,
        )
        freeze = approvals.create(
            "ws_1", "human", "code.derivation.freeze",
            target_type="code_derivation",
            target_id="deriv_1",
            target_digest="sha256:" + "e" * 64,
        )
        row = registry.create_from_derivation(
            "ws_1", "u1",
            {
                **release_payload(contract_id="tc_1", contract_hash="sha256:abc"),
                "approval_id": freeze.approval_id,
            },
        )
        self.assertEqual(row["contract_id"], "tc_1")
        approval = approvals.create(
            "ws_1", "human", "tool.release.approve",
            target_type="tool_release",
            target_id="scanpy.qc@1.0.0",
            target_digest=tool_release_digest(registry.get("ws_1", "scanpy.qc", "1.0.0")),
        )
        registry.approve(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=approval.approval_id,
        )
        self.assertEqual(registry.get("ws_1", "scanpy.qc", "1.0.0")["release_status"], "approved")

    def test_release_rejects_wrong_contract_hash(self):
        registry = ToolReleaseRegistry(ToolRegistry(FakeTools()), FakeDerivations(derivation()), contracts=FakeContracts(CONTRACT))
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.create_from_derivation("ws_1", "u1", release_payload(contract_id="tc_1", contract_hash="sha256:wrong"))
        self.assertEqual(ctx.exception.code, "contract_hash_mismatch")


if __name__ == "__main__":
    unittest.main()
