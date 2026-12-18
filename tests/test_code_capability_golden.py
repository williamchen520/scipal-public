"""Golden regression tasks for the code capability contract."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from services.agents.bio_code import CodeAuthoringRequest, LocalCodeAuthoringProvider
from services.runtime.code_parameters import extract_from_files

FIXTURES = Path(__file__).parent / "fixtures" / "code_capability"


class CodeCapabilityGoldenTest(unittest.TestCase):
    def test_parameter_contract_goldens(self):
        cases = json.loads((FIXTURES / "parameters.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["id"]):
                result = extract_from_files(case["files"]).to_dict()
                actual = {
                    f"{item['source']}:{item['name']}": item
                    for item in result["parameters"]
                }
                for key, expected in case["expected"]["parameters"].items():
                    self.assertIn(key, actual)
                    for field, value in expected.items():
                        self.assertEqual(
                            actual[key][field], value,
                            f"{case['id']} {key} {field}",
                        )
                self.assertEqual(
                    result["critical_parameters"],
                    case["expected"]["critical_parameters"],
                )
                self.assertEqual(
                    result["hidden_critical"],
                    case["expected"]["hidden_critical"],
                )

    def test_proposal_contract_golden(self):
        fixture = json.loads((FIXTURES / "proposal.json").read_text(encoding="utf-8"))
        provider = LocalCodeAuthoringProvider(
            lambda query, top_k: fixture["hits"],
            lambda system, user: json.dumps(fixture["completion"]),
        )
        proposal = provider.propose(CodeAuthoringRequest(
            task="add qc script", target_paths=("scripts/qc.py",),
        ))
        expected = fixture["expected"]
        self.assertEqual([item["path"] for item in proposal.files], expected["files"])
        self.assertEqual(list(proposal.citations), expected["citations"])
        self.assertEqual(
            list(proposal.critical_parameters), expected["critical_parameters"],
        )
        self.assertEqual(list(proposal.hidden_critical), expected["hidden_critical"])
        actual = {
            f"{item['source']}:{item['name']}": item
            for item in proposal.parameters
        }
        for key, fields in expected["parameters"].items():
            self.assertIn(key, actual)
            for field, value in fields.items():
                self.assertEqual(actual[key][field], value)


if __name__ == "__main__":
    unittest.main()
