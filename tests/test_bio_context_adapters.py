"""BioContextPack adapter tests."""
from __future__ import annotations

import json
import unittest

from services.runtime.bio_context import ContextPackError, validate_context_pack
from services.runtime.bio_context_adapters import BioContextAssembler


class _FakeCases:
    def __init__(self, case=None):
        self.case = case

    def get_case(self, workspace_id, case_id):
        return self.case

    def list_task_graphs(self, workspace_id, case_id):
        return [{
            "task_graph_id": "tg_1", "version": 1,
            "status": "approved", "plan_hash": "sha256:plan",
        }]

    def list_runs(self, workspace_id, case_id):
        return [{
            "run_id": "run_1", "status": "completed",
            "tool_id": "scanpy.qc", "tool_version": "1.0.0",
            "planned_json": {"raw": "must-not-leak"},
        }]


class _FakeInspections:
    def list_episodes(self, workspace_id, *, tool_id=""):
        return [{
            "episode_id": "ep_1", "tool_id": "scanpy.qc",
            "tool_version": "1.0.0", "status": "reviewed",
            "code_digest": "sha256:code", "draft_json": {"raw": "must-not-leak"},
        }]

    def list_skills(self, workspace_id, *, tool_id=""):
        return [{
            "skill_id": "skill_1", "tool_id": "scanpy.qc",
            "tool_version": "1.0.0", "status": "candidate",
        }]


class BioContextAdapterTests(unittest.TestCase):
    def test_builds_bounded_pack_without_raw_payloads(self):
        case = {
            "case_id": "case_1", "title": "Sepsis QC", "objective": "QC",
            "assay": "RNA-seq", "organism": "human", "data_class": "public",
            "mode": "research", "updated_at": "2026-12-21T00:00:00+00:00",
            "context_json": {"raw": "must-not-leak"},
        }
        assembler = BioContextAssembler(
            cases=_FakeCases(case), inspections=_FakeInspections(),
        )
        pack = assembler.build(
            workspace_id="ws_1", case_id="case_1", stage="plan",
            tool_release={
                "tool_id": "scanpy.qc", "version": "1.0.0",
                "status": "active", "release_status": "approved",
                "license": "MIT",
            },
            evidence_refs=["ev_1"],
            audit_events=[{
                "event_id": "evt_1", "action": "tool.release.approved",
                "result": "succeeded", "actor_id": "alice",
            }],
        )
        self.assertEqual(validate_context_pack(pack), [])
        text = json.dumps(pack, ensure_ascii=False)
        self.assertNotIn("must-not-leak", text)
        types = {node["type"] for node in pack["nodes"]}
        self.assertTrue({"case_context", "task_graph", "run", "tool_release",
                         "inspection_episode", "candidate_skill", "evidence_ref",
                         "audit_event"} <= types)
        self.assertTrue(any(edge["relation"] == "ground" for edge in pack["edges"]))

    def test_missing_case_is_rejected(self):
        assembler = BioContextAssembler(
            cases=_FakeCases(None), inspections=_FakeInspections(),
        )
        with self.assertRaises(ContextPackError):
            assembler.build(workspace_id="ws_1", case_id="case_1", stage="plan")


if __name__ == "__main__":
    unittest.main()
