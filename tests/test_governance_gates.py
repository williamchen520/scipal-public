from __future__ import annotations

import unittest

from services.governance.gates import (
    GateError,
    code_release_gate_results,
    gate_result,
    summarize_gate,
)


class GateResultTests(unittest.TestCase):
    def test_unknown_and_incomplete_are_blocking(self):
        results = [
            gate_result("C-01", "PASS"),
            gate_result("C-02", "UNKNOWN"),
            gate_result("C-03", "INCOMPLETE"),
            gate_result("C-04", "NOT_APPLICABLE"),
        ]
        summary = summarize_gate(results)
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["counts"]["UNKNOWN"], 1)
        self.assertEqual(summary["counts"]["INCOMPLETE"], 1)
        self.assertEqual(len(summary["blocking"]), 2)
        self.assertEqual(summary["verified"], 1)

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(GateError):
            gate_result("C-01", "MAYBE")

    def test_code_release_gates_require_passed_tests_and_evidence(self):
        results = code_release_gate_results(
            derivation_status="candidate",
            test_status="passed",
            tests_present=True,
            sbom_present=True,
            license_present=True,
            contract_bound=True,
        )
        self.assertTrue(summarize_gate(results)["ok"])
        failed = code_release_gate_results(
            derivation_status="rejected",
            test_status="not_run",
            tests_present=False,
            sbom_present=False,
            license_present=False,
            contract_bound=False,
        )
        self.assertFalse(summarize_gate(failed)["ok"])
        statuses = {item.rule_id: item.status for item in failed}
        self.assertEqual(statuses["C-01"], "FAIL")
        self.assertEqual(statuses["C-02"], "INCOMPLETE")
        self.assertEqual(statuses["C-03"], "INCOMPLETE")

    def test_unbound_contract_is_not_applicable(self):
        results = code_release_gate_results(
            derivation_status="candidate",
            test_status="passed",
            tests_present=True,
            sbom_present=True,
            license_present=True,
            contract_bound=None,
        )
        statuses = {item.rule_id: item.status for item in results}
        self.assertEqual(statuses["C-06"], "NOT_APPLICABLE")
        self.assertTrue(summarize_gate(results)["ok"])


if __name__ == "__main__":
    unittest.main()
