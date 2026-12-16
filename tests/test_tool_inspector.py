"""K2: ToolInspector extractors and separate docs/literature evidence."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.tool_inspector import (
    RagEvidenceResolver,
    ToolInspector,
    ToolInspectorError,
    extract_argparse,
    extract_cli_help,
    extract_json_schema,
    extract_nextflow_params,
)


ARGPARSE_SOURCE = """
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--min-genes", dest="min_genes", type=int, default=200, help="min genes")
parser.add_argument("--max_genes", default=2500, help="max genes")
parser.add_argument("--resolution", type=float, default=1.0, help="leiden resolution")
"""


class FakeResolver:
    def resolve(self, tool_id, tool_version, parameter):
        return {
            "docs": [{"source_kind": "tool_doc", "text": "doc text", "ref": "docs/qc", "evidence_id": "e1"}] if parameter == "max_genes" else [],
            "literature": [{"source_kind": "literature", "text": "paper text", "ref": "paper/1", "evidence_id": "e2"}] if parameter == "resolution" else [],
            "errors": [],
        }


class ChangedDocResolver(FakeResolver):
    def resolve(self, tool_id, tool_version, parameter):
        result = super().resolve(tool_id, tool_version, parameter)
        for item in result["docs"]:
            item["text"] = "changed doc text"
            item["doc_version"] = "2.0"
        return result


class ToolInspectorTest(unittest.TestCase):
    def test_argparse_extraction(self):
        items = extract_argparse(ARGPARSE_SOURCE)
        names = [item["name"] for item in items]
        self.assertEqual(names, ["min_genes", "max_genes", "resolution"])
        self.assertEqual(items[0]["default"], 200)

    def test_other_extractors(self):
        help_items = extract_cli_help("  --genome-build TEXT   reference build\n")
        self.assertEqual(help_items[0]["name"], "genome_build")
        schema_items = extract_json_schema({"properties": {"min_genes": {"type": "integer", "default": 200}}, "required": ["min_genes"]})
        self.assertEqual(schema_items[0]["name"], "min_genes")
        nf_items = extract_nextflow_params("params.max_cpus = 8\nparams.enable_qc = true\n")
        self.assertEqual([item["name"] for item in nf_items], ["max_cpus", "enable_qc"])
        self.assertEqual(nf_items[0]["default"], 8)

    def test_inspection_keeps_evidence_sources_separate(self):
        draft = ToolInspector(FakeResolver()).inspect({
            "tool_id": "scanpy", "tool_version": "1.0.0", "code_digest": "sha256:abc",
            "sources": [{"kind": "python_argparse", "text": ARGPARSE_SOURCE}],
        })
        self.assertTrue(draft["inspection"]["requires_human_review"])
        self.assertEqual(draft["param_meta"]["max_genes"]["docs_evidence"][0]["source_kind"], "tool_doc")
        self.assertEqual(draft["param_meta"]["resolution"]["literature_evidence"][0]["source_kind"], "literature")
        self.assertEqual(draft["param_meta"]["max_genes"]["docs_evidence"], [
            {"source_kind": "tool_doc", "text": "doc text", "ref": "docs/qc", "evidence_id": "e1"}
        ])
        self.assertIn("max_genes", draft["critical_parameters"])
        self.assertEqual(draft["gate_policy"]["max_genes"], "review_required")

    def test_rag_resolver_queries_two_capabilities(self):
        calls = []
        def query(**kwargs):
            calls.append((kwargs["capability"], kwargs.get("filters")))
            if kwargs["capability"] == "doc_search":
                return {"results": [{"text": "docs", "path": "p", "evidence_id": "e1"}]}
            return {"results": [{"paragraph": "paper", "paper_id": "pm1", "para_id": "p1", "evidence_id": "e2"}]}
        result = RagEvidenceResolver(query_fn=query).resolve("scanpy", "1.0.0", "max_genes")
        self.assertEqual(calls[0][0], "tool_doc_search")
        self.assertEqual(calls[0][1], {"source_kind": "tool_doc", "tool_id": "scanpy", "tool_version": "1.0.0"})
        self.assertEqual(calls[1][0], "evidence_search")
        self.assertEqual(result["docs"][0]["source_kind"], "tool_doc")
        self.assertEqual(result["literature"][0]["source_kind"], "literature")

    def test_inspection_builds_memory_skeleton_and_derived_findings(self):
        payload = {
            "tool_id": "scanpy", "tool_version": "1.0.0", "code_digest": "sha256:abc",
            "sources": [{"kind": "python_argparse", "text": ARGPARSE_SOURCE}],
        }
        draft = ToolInspector(FakeResolver()).inspect(payload)
        memory = draft["inspection"]["memory"]
        self.assertEqual(memory["scheme"], "tool_inspector_memory_v1")
        self.assertTrue(memory["episodic"]["episode_id"].startswith("insp_"))
        self.assertEqual(memory["episodic"]["status"], "draft_pending_review")
        self.assertEqual(memory["procedural"], [])
        self.assertTrue(draft["docs_snapshot"]["evidence_digest"])
        changed = ToolInspector(ChangedDocResolver()).inspect(payload)
        self.assertNotEqual(
            draft["docs_snapshot"]["evidence_digest"],
            changed["docs_snapshot"]["evidence_digest"],
        )
        semantic_pairs = {(item["parameter"], item["source_kind"]) for item in memory["semantic"]}
        self.assertIn(("max_genes", "tool_doc"), semantic_pairs)
        self.assertIn(("resolution", "literature"), semantic_pairs)
        failures = [item for item in draft["failure_modes"] if item["parameter"] == "min_genes"]
        self.assertEqual(failures[0]["kind"], "unsupported_critical_parameter")
        self.assertEqual(failures[0]["status"], "candidate")
        self.assertTrue(failures[0]["provenance"])
        check_kinds = {item["kind"] for item in draft["recommended_checks"]}
        self.assertIn("collect_official_doc_evidence", check_kinds)
        self.assertIn("verify_critical_parameter_with_official_docs", check_kinds)
        second = ToolInspector(FakeResolver()).inspect(payload)
        self.assertEqual(
            memory["episodic"]["episode_id"],
            second["inspection"]["memory"]["episodic"]["episode_id"],
        )

    def test_conflict_and_payload_memory_are_sourced(self):
        source_a = 'parser.add_argument("--resolution", dest="resolution", type=float, default=1.0)'
        source_b = 'parser.add_argument("--resolution", dest="resolution", type=float, default=2.0)'
        draft = ToolInspector(FakeResolver()).inspect({
            "tool_id": "scanpy", "tool_version": "1.0.0", "code_digest": "sha256:abc",
            "sources": [
                {"kind": "python_argparse", "text": source_a},
                {"kind": "python_argparse", "text": source_b},
            ],
            "known_issues": [{"kind": "manual_issue", "parameter": "resolution"}],
            "failure_modes": ["manual failure"],
            "recommended_checks": [{"kind": "manual_check", "parameter": "resolution"}],
            "validation_refs": ["L1:run1"],
        })
        issue_kinds = [item["kind"] for item in draft["known_issues"]]
        self.assertIn("conflicting_default", issue_kinds)
        self.assertIn("manual_issue", issue_kinds)
        manual = next(item for item in draft["known_issues"] if item["kind"] == "manual_issue")
        self.assertEqual(manual["status"], "candidate")
        self.assertIn(
            {"source_kind": "payload", "ref": "payload:known_issues"},
            manual["provenance"],
        )
        self.assertIn(
            "resolve_conflicting_default",
            {item["kind"] for item in draft["recommended_checks"]},
        )
        wrapped = next(item for item in draft["failure_modes"] if item["kind"] == "failure_modes")
        self.assertEqual(wrapped["value"], "manual failure")
        self.assertEqual(draft["validation_refs"], [
            {"source_kind": "payload", "ref": "L1:run1"},
        ])
        with self.assertRaises(ToolInspectorError):
            ToolInspector(FakeResolver()).inspect({
                "tool_id": "scanpy", "tool_version": "1.0.0", "code_digest": "sha256:abc",
                "sources": [], "known_issues": "bad",
            })


class ToolInspectorRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_inspect_route(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspector") as inspector:
            inspector.return_value.inspect.return_value = {"tool_id": "scanpy", "params_schema": {}}
            response = self.client.post("/api/bio/tool-contracts/inspect", json={"tool_id": "scanpy"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "inspection_draft_requires_human_review")


if __name__ == "__main__":
    unittest.main()
