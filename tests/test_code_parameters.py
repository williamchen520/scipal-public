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
            "path": "scripts/qc.cpp",
            "content": "int main() { return 0; }\n",
        }])
        self.assertEqual(result.unsupported_files, ("scripts/qc.cpp",))

    def test_r_optparse_options_are_extracted(self):
        files = [{
            "path": "scripts/qc.R",
            "content": (
                'option_list <- list(\n'
                '  make_option(c("--min-genes"), type="integer", default=200, help="minimum genes"),\n'
                '  make_option(c("--seed"), type="integer", default=0)\n'
                ')\n'
            ),
        }]
        result = extract_from_files(files).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["min_genes"]["source"], "r")
        self.assertEqual(names["min_genes"]["default"], 200)
        self.assertTrue(names["min_genes"]["critical"])

    def test_shell_defaults_are_extracted(self):
        files = [{
            "path": "scripts/run.sh",
            "content": 'MIN_GENES="${MIN_GENES:-200}"\nSEED="${SEED:-0}"\n',
        }]
        result = extract_from_files(files).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["MIN_GENES"]["default"], 200)
        self.assertEqual(names["SEED"]["default"], 0)

    def test_yaml_and_snakemake_parameters_are_extracted(self):
        files = [
            {
                "path": "config/qc.yaml",
                "content": "qc:\n  min_genes: 200\n  reference: hg38\n",
            },
            {
                "path": "workflow/Snakefile",
                "content": (
                    "config = {}\n"
                    "MIN_GENES = config.get('min_genes', 200)\n"
                    "REFERENCE = config['reference']\n"
                ),
            },
        ]
        result = extract_from_files(files).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["qc.min_genes"]["source"], "yaml")
        self.assertTrue(names["qc.reference"]["critical"])
        self.assertEqual(names["min_genes"]["source"], "snakemake")
        self.assertEqual(names["min_genes"]["default"], 200)
        self.assertTrue(names["reference"]["required"])


if __name__ == "__main__":
    unittest.main()
