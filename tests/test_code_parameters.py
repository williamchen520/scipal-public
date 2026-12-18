"""Effective parameter extraction tests."""
from __future__ import annotations

import unittest

from services.runtime.code_parameters import extract_from_files


class CodeParameterExtractionTest(unittest.TestCase):
    def test_python_cli_and_hidden_critical_constant(self):
        files = [{
            "path": "scripts/qc.py",
            "content": (
                "import argparse\n"
                "THRESHOLD = 0.05\n"
                "parser = argparse.ArgumentParser()\n"
                "parser.add_argument('--min-genes', type=int, default=200, help='minimum genes')\n"
                "parser.add_argument('--seed', type=int, default=0)\n"
                "parser.add_argument('--output', default='out.txt')\n"
            ),
        }]
        result = extract_from_files(files).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["min_genes"]["source"], "cli")
        self.assertTrue(names["min_genes"]["critical"])
        self.assertEqual(names["min_genes"]["default"], 200)
        self.assertTrue(names["seed"]["critical"])
        self.assertFalse(names["output"]["critical"])
        self.assertIn("THRESHOLD", result["hidden_critical"])
        self.assertTrue(names["THRESHOLD"]["hidden"])

    def test_nextflow_params_are_classified(self):
        files = [{
            "path": "workflow/main.nf",
            "content": (
                "params.resolution = 1.0\n"
                "params.reference = 'hg38'\n"
                "params.outdir = 'results'\n"
            ),
        }]
        result = extract_from_files(files).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["resolution"]["source"], "nextflow")
        self.assertTrue(names["resolution"]["critical"])
        self.assertTrue(names["reference"]["critical"])
        self.assertFalse(names["outdir"]["critical"])
        self.assertEqual(result["hidden_critical"], [])

    def test_unsupported_language_is_reported(self):
        result = extract_from_files([{
            "path": "scripts/qc.R",
            "content": "x <- 1\n",
        }])
        self.assertEqual(result.unsupported_files, ("scripts/qc.R",))


if __name__ == "__main__":
    unittest.main()
