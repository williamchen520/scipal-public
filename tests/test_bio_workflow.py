"""S1.0: workflow contract and parameter-impact tests."""

from __future__ import annotations

import unittest

from services.runtime.bio_workflow import (
    WorkflowContractError,
    action_units,
    affected_nodes,
    contract_hash,
    validate_contract,
)


def contract():
    return {
        "mode": "stepwise",
        "nodes": [
            {"node_id": "qc", "code_release_id": "scanpy.qc@1", "code_digest": "sha256:qc", "entrypoint": "scanpy",
             "params_schema": {"min_genes": {}, "min_cells": {}}, "gate_policy": "review_after", "checkpoint": True},
            {"node_id": "filter", "code_release_id": "scanpy.filter@1", "code_digest": "sha256:filter", "entrypoint": "scanpy",
             "params_schema": {"max_genes": {}, "pct_mito": {}}, "gate_policy": "approve_before", "checkpoint": True},
            {"node_id": "cluster", "code_release_id": "scanpy.cluster@1", "code_digest": "sha256:cluster", "entrypoint": "scanpy",
             "params_schema": {"leiden_resolution": {}, "n_neighbors": {}}, "gate_policy": "review_after", "checkpoint": True},
            {"node_id": "markers", "code_release_id": "scanpy.markers@1", "code_digest": "sha256:markers", "entrypoint": "scanpy",
             "params_schema": {}, "gate_policy": "none", "checkpoint": True},
            {"node_id": "report", "code_release_id": "scanpy.report@1", "code_digest": "sha256:report", "entrypoint": "scanpy",
             "params_schema": {}, "gate_policy": "review_after", "checkpoint": False},
        ],
        "edges": [
            {"from": "qc", "to": "filter"}, {"from": "filter", "to": "cluster"},
            {"from": "cluster", "to": "markers"}, {"from": "markers", "to": "report"},
        ],
    }


class BioWorkflowTest(unittest.TestCase):
    def test_contract_hash_is_stable_and_sensitive(self):
        first = contract()
        second = contract()
        self.assertEqual(contract_hash(first), contract_hash(second))
        second["nodes"][0]["gate_policy"] = "none"
        self.assertNotEqual(contract_hash(first), contract_hash(second))

    def test_invalid_contracts(self):
        with self.assertRaises(WorkflowContractError):
            validate_contract({"nodes": [{"node_id": "x"}], "edges": []})
        duplicate = contract()
        duplicate["nodes"].append(dict(duplicate["nodes"][0]))
        with self.assertRaises(WorkflowContractError):
            validate_contract(duplicate)
        cycle = contract()
        cycle["edges"].append({"from": "report", "to": "qc"})
        with self.assertRaises(WorkflowContractError):
            validate_contract(cycle)
        bad_gate = contract()
        bad_gate["nodes"][0]["gate_policy"] = "auto"
        with self.assertRaises(WorkflowContractError):
            validate_contract(bad_gate)

    def test_downstream_parameter_only_affects_cluster(self):
        self.assertEqual(affected_nodes(contract(), {"leiden_resolution"}), ["cluster", "markers", "report"])

    def test_upstream_parameter_rewinds_filter(self):
        self.assertEqual(affected_nodes(contract(), {"max_genes"}), ["filter", "cluster", "markers", "report"])

    def test_unknown_parameter_has_no_impact(self):
        self.assertEqual(affected_nodes(contract(), {"unknown"}), [])

    def test_action_units_are_contract_versioned(self):
        units = action_units(contract())
        self.assertEqual(
            [unit.node_id for unit in units],
            ["qc", "filter", "cluster", "markers", "report"],
        )
        self.assertEqual(units[0].version, contract_hash(contract()))
        self.assertEqual(units[0].unit_id, f"{units[0].version}:qc")
        self.assertTrue(units[0].checkpoint)
        changed = contract()
        changed["nodes"][0]["gate_policy"] = "none"
        self.assertNotEqual(action_units(changed)[0].version, units[0].version)


if __name__ == "__main__":
    unittest.main()
