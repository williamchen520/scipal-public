"""K4: CLI/Python/Nextflow adapter selection from approved contract."""

from __future__ import annotations

import unittest

from services.runtime.tool_adapters import AdapterError, build_adapter_plan
from services.runtime.tool_contracts import contract_hash


def approved_contract():
    body = {
        "tool_id": "flow.qc", "tool_version": "1.0.0",
        "code_digest": "sha256:" + "a" * 64, "params_schema": {"min_reads": {"type": "integer"}},
        "critical_parameters": ["min_reads"], "gate_policy": {"min_reads": "review_required"},
    }
    return {"contract_id": "tc_1", "contract_hash": contract_hash(body), "status": "approved", "contract": body,
            "tool_id": "flow.qc", "tool_version": "1.0.0"}


def tool(**overrides):
    data = {
        "tool_id": "flow.qc", "version": "1.0.0", "engine_ref": "nextflow:flow/qc@1.0.1",
        "entrypoint": "main.nf", "image_digest": "sha256:" + "a" * 64,
        "container_image": "registry.example/flow@sha256:" + "a" * 64,
    }
    data.update(overrides)
    return data


class ToolAdapterTest(unittest.TestCase):
    def test_nextflow_adapter(self):
        plan = build_adapter_plan(tool(), approved_contract())
        self.assertEqual(plan["adapter"], "nextflow")
        self.assertEqual(plan["contract_id"], "tc_1")
        self.assertEqual(plan["critical_parameters"], ["min_reads"])

    def test_python_and_cli_adapters(self):
        python_plan = build_adapter_plan(tool(engine_ref="local:demo", entrypoint="step.py"), approved_contract())
        self.assertEqual(python_plan["adapter"], "python")
        cli_plan = build_adapter_plan(tool(engine_ref="local:cadd", entrypoint="CADD.sh"), approved_contract())
        self.assertEqual(cli_plan["adapter"], "cli")

    def test_adapter_rejects_unapproved_or_mismatched_contract(self):
        contract = approved_contract()
        contract["status"] = "draft"
        with self.assertRaises(AdapterError) as ctx:
            build_adapter_plan(tool(), contract)
        self.assertEqual(ctx.exception.code, "contract_not_approved")
        contract = approved_contract()
        with self.assertRaises(AdapterError) as ctx:
            build_adapter_plan(tool(contract_hash="sha256:wrong"), contract)
        self.assertEqual(ctx.exception.code, "contract_hash_mismatch")

    def test_nextflow_requires_container(self):
        with self.assertRaises(AdapterError) as ctx:
            build_adapter_plan(tool(container_image=""), approved_contract())
        self.assertEqual(ctx.exception.code, "container_image_required")


if __name__ == "__main__":
    unittest.main()
