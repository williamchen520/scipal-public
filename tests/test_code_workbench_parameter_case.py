"""Hidden critical-parameter hero-case tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.run_code_workbench_parameter_case import run_case


class CodeWorkbenchParameterCaseTests(unittest.TestCase):
    def test_case_extracts_hidden_threshold(self):
        case = json.loads(
            Path("eval/hero/code_workbench_parameter_case.json").read_text(encoding="utf-8")
        )
        report = run_case(case)
        self.assertTrue(report["matches"]["critical_parameters"])
        self.assertTrue(report["matches"]["hidden_critical"])
        self.assertTrue(report["matches"]["parameters"])
        self.assertEqual(report["actual"]["hidden_critical"], ["THRESHOLD"])
        self.assertEqual(report["actual"]["parameters"]["constant:THRESHOLD"]["default"], 0.05)


if __name__ == "__main__":
    unittest.main()
