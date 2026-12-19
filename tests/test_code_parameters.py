"""Effective parameter extraction tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.runtime.code_parameters import (
    compare_parameter_digests,
    effective_parameter_digests,
    extract_from_pdf,
    extract_from_pdf_text,
    extract_from_files,
    extract_inferred_parameters,
    parameter_digests,
)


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
        self.assertEqual(names["min_genes"]["origin"], "cli")
        self.assertEqual(names["min_genes"]["confidence"], 1.0)
        self.assertIn("minimum genes", names["min_genes"]["evidence_excerpt"])
        self.assertFalse(names["min_genes"]["unresolved"])
        self.assertFalse(names["min_genes"]["nullable"])
        self.assertEqual(names["min_genes"]["return_type"], "integer")
        self.assertEqual(names["min_genes"]["unresolved_reason"], "")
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
        self.assertEqual(names["reference"]["origin"], "snakemake")
        self.assertTrue(names["reference"]["unresolved"])
        self.assertEqual(names["reference"]["confidence"], 0.5)
        self.assertTrue(names["reference"]["nullable"])
        self.assertEqual(names["reference"]["return_type"], "string")
        self.assertEqual(names["reference"]["unresolved_reason"], "required_without_default")

    def test_parameter_digests_separate_scientific_critical_and_runtime(self):
        parameters = [
            {"name": "min_genes", "default": 200, "type": "integer", "critical": True},
            {"name": "alpha", "default": 0.05, "type": "number", "critical": False},
            {"name": "threads", "default": 4, "type": "integer", "critical": False},
        ]
        base = parameter_digests(parameters)
        changed_critical = parameter_digests(
            [dict(item, default=400 if item["name"] == "min_genes" else item["default"])
             for item in parameters]
        )
        changed_scientific = parameter_digests(
            [dict(item, default=0.1 if item["name"] == "alpha" else item["default"])
             for item in parameters]
        )
        changed_runtime = parameter_digests(
            [dict(item, default=8 if item["name"] == "threads" else item["default"])
             for item in parameters]
        )
        self.assertTrue(base.parameter_digest.startswith("sha256:"))
        self.assertNotEqual(base.parameter_digest, changed_critical.parameter_digest)
        self.assertNotEqual(base.critical_parameter_digest, changed_critical.critical_parameter_digest)
        self.assertEqual(base.parameter_digest, changed_runtime.parameter_digest)
        self.assertNotEqual(base.runtime_parameter_digest, changed_runtime.runtime_parameter_digest)
        self.assertEqual(base.critical_parameter_digest, changed_scientific.critical_parameter_digest)
        self.assertEqual(compare_parameter_digests(base, base), "current")
        self.assertEqual(compare_parameter_digests(base, changed_critical), "stale")
        self.assertEqual(compare_parameter_digests(base, changed_scientific), "stale_warning")
        self.assertEqual(compare_parameter_digests(base, changed_runtime), "runtime_changed")

    def test_effective_digests_apply_run_overrides(self):
        base = [
            {"name": "min_genes", "default": 200, "type": "integer", "critical": True},
            {"name": "alpha", "default": 0.05, "type": "number", "critical": False},
            {"name": "threads", "default": 4, "type": "integer", "critical": False},
        ]
        stored = parameter_digests(base)
        current = effective_parameter_digests(
            base, {"min_genes": 400, "alpha": 0.1, "threads": 8},
        )
        self.assertEqual(compare_parameter_digests(stored, current), "stale")
        noncritical = effective_parameter_digests(base, {"alpha": 0.1})
        self.assertEqual(compare_parameter_digests(stored, noncritical), "stale_warning")
        runtime = effective_parameter_digests(base, {"threads": 8})
        self.assertEqual(compare_parameter_digests(stored, runtime), "runtime_changed")
        unknown = effective_parameter_digests(base, {"unseen": 1})
        self.assertEqual(compare_parameter_digests(stored, unknown), "stale")

    def test_document_parameters_are_marked_inferred(self):
        result = extract_from_files([{
            "path": "docs/cli.md",
            "content": (
                "--min-genes INTEGER default=200 minimum genes\n"
                "--reference TEXT reference genome\n"
            ),
        }]).to_dict()
        names = {item["name"]: item for item in result["parameters"]}
        self.assertEqual(names["min_genes"]["origin"], "inferred")
        self.assertEqual(names["min_genes"]["source"], "docs")
        self.assertEqual(names["min_genes"]["confidence"], 0.4)
        self.assertEqual(names["min_genes"]["default"], 200)
        self.assertEqual(names["min_genes"]["return_type"], "integer")
        self.assertFalse(names["min_genes"]["unresolved"])
        self.assertIn("min-genes", names["min_genes"]["evidence_excerpt"])
        self.assertTrue(names["reference"]["unresolved"])
        self.assertEqual(
            names["reference"]["unresolved_reason"],
            "inferred_without_default",
        )

    def test_pdf_text_parameters_are_marked_inferred(self):
        result = extract_from_pdf_text(
            "--threads INTEGER default=4 worker threads\n",
            path="paper.pdf",
        ).to_dict()
        item = result["parameters"][0]
        self.assertEqual(item["source"], "pdf")
        self.assertEqual(item["origin"], "inferred")
        self.assertEqual(item["confidence"], 0.4)
        self.assertEqual(item["default"], 4)
        self.assertEqual(item["file"], "paper.pdf")

    def test_pdf_file_parameters_are_extracted(self):
        try:
            import pymupdf as fitz
        except ImportError:
            self.skipTest("PyMuPDF unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.pdf"
            document = fitz.open()
            page = document.new_page()
            page.insert_text((72, 72), "--threads INTEGER default=4")
            document.save(str(path))
            document.close()
            result = extract_from_pdf(str(path)).to_dict()
        item = result["parameters"][0]
        self.assertEqual(item["name"], "threads")
        self.assertEqual(item["source"], "pdf")
        self.assertEqual(item["origin"], "inferred")
        self.assertEqual(item["confidence"], 0.4)
        self.assertEqual(item["default"], 4)

    def test_llm_inferred_parameters_are_capped_and_unresolved(self):
        result = extract_inferred_parameters(
            [{
                "name": "reference",
                "type": "string",
                "evidence": "LLM inferred reference path",
                "confidence": 0.99,
            }],
            source="llm",
            confidence=0.99,
        ).to_dict()
        item = result["parameters"][0]
        self.assertEqual(item["source"], "llm")
        self.assertEqual(item["origin"], "inferred")
        self.assertEqual(item["confidence"], 0.4)
        self.assertTrue(item["unresolved"])
        self.assertEqual(item["unresolved_reason"], "inferred_without_default")
        self.assertEqual(item["evidence_excerpt"], "LLM inferred reference path")


if __name__ == "__main__":
    unittest.main()
