"""Minimal regression coverage for previously untested or thinly tested services."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.ai.envelope_builder import EnvelopeBuilder
from services.ai.rag_validator import RAGValidator
from services.data.version_manager import VersionManager
from services.experiments.compare import compare_planned_actual
from services.ingest_quality.paragraph_filter import index_skip_reason
from services.pdf.annotator import PdfAnnotator
from services.platform.libraries import LibraryError, create_library
from services.rag_control.agreement import cohen_kappa
from services.rag_control.finalization import canonical_json
from services.workflow.run import load_spec
from services.workflow.stages import sanitize_references
from services.writing.writing_service import WritingService


class ServiceRegressionTest(unittest.TestCase):
    def test_workflow_load_spec_and_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.json"
            path.write_text(json.dumps({"topic": "review topic", "limits": {"k": 2}}), encoding="utf-8")
            spec = load_spec(path)
        self.assertEqual(spec.topic, "review topic")
        self.assertEqual(spec.limits, {"k": 2})
        refs = sanitize_references(
            [
                {"title": "# A paper", "authors": "A. Author", "year": "2026"},
                {"title": "A paper", "authors": "ignored duplicate"},
            ]
        )
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0]["title"], "A paper")

    def test_workflow_rejects_empty_topic(self):
        with self.assertRaises(ValueError):
            from services.workflow.types import WorkflowSpec

            WorkflowSpec(topic="  ")

    def test_data_version_manager_registers_and_creates_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = VersionManager(storage_dir=tmp)
            source = manager.register_source(
                "pubmed", "pubmed", "PubMed", max_papers_per_sync=50,
            )
            self.assertEqual(source.source_id, "pubmed")
            self.assertEqual(manager.get_incremental_query_params("pubmed")["max_papers"], 50)
            task = manager.create_sync_task("pubmed", max_papers=100)
            self.assertIsNotNone(task)
            self.assertEqual(task.max_papers, 50)

    def test_rag_control_kappa_and_canonical_json(self):
        self.assertEqual(cohen_kappa(["yes", "no"], ["yes", "no"]), 1.0)
        self.assertIsNone(cohen_kappa(["yes"], []))
        payload = canonical_json(
            {
                "multi_run_id": "m1",
                "query": "q",
                "rag_ids": ["code"],
                "groups": [],
                "adjudications": [],
                "conflicts": [],
            },
            {"reviewer_count": 0},
        )
        self.assertEqual(
            payload,
            '{"adjudications":[],"agreement":{"reviewer_count":0},'
            '"conflicts":[],"groups":[],"multi_run_id":"m1","query":"q","rag_ids":["code"]}',
        )

    def test_experiment_compare_reports_deviation(self):
        result = compare_planned_actual({"threshold": 0.5}, {"threshold": 0.7, "extra": 1})
        summary = result["summary"]
        self.assertEqual(summary["changed"], 1)
        self.assertEqual(summary["unplanned"], 1)
        self.assertFalse(summary["compliant"])

    def test_ai_envelope_and_validator(self):
        envelope = EnvelopeBuilder().build(
            {
                "papers": [{"title": "Paper", "year": 2026, "authors": "A."}],
                "text": [{"snippet": "Evidence"}],
            },
            "question",
        )
        self.assertEqual(envelope["required_item_ids"], ["P01", "T01"])
        report = RAGValidator().validate("Only [P01] is cited.", ["P01", "T01"])
        self.assertFalse(report["passed"])
        self.assertEqual(report["missing"], ["T01"])

    def test_pdf_annotator_rejects_unknown_annotation_type(self):
        result = PdfAnnotator("unused.db", ".").add_annotation(
            "paper_1", 1, "bogus", [0, 0, 10, 10],
        )
        self.assertFalse(result["success"])
        self.assertIn("不支持的注释类型", result["error"])

    def test_platform_library_rejects_secret_config(self):
        with self.assertRaises(LibraryError):
            create_library(
                owner_user_id="u1",
                workspace_id="ws1",
                kind="docs",
                name="Docs",
                config={"token": "secret"},
            )

    def test_ingest_quality_skips_reference_and_short_paragraphs(self):
        self.assertEqual(index_skip_reason("x", "References"), "reference_section")
        self.assertEqual(index_skip_reason("short", "Introduction"), "too_short")
        self.assertEqual(
            index_skip_reason("A complete scientific paragraph with enough letters and context.", "Introduction"),
            "",
        )

    def test_writing_service_loads_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "small.md").write_text("writing rules", encoding="utf-8")
            service = WritingService.__new__(WritingService)
            service.prompts_dir = tmp
            self.assertEqual(service._load_prompt("small.md"), "writing rules")
            self.assertEqual(service._load_prompt("missing.md"), "")


if __name__ == "__main__":
    unittest.main()
