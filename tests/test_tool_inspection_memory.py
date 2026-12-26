"""ToolInspector episodic memory, failure attribution and candidate skills."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.tool_inspection_memory import (
    InspectionMemoryError,
    dependency_hash,
    is_episode_stale,
    validate_failure_cause,
    validate_skill_source_episodes,
)
from services.runtime.skill_versioning import (
    SkillBindingError,
    build_upgrade_proposal,
    resolve_skill_bindings,
    skill_snapshot,
)
from services.runtime.knowledge_sedimentation import (
    KnowledgeError,
    SedimentationPolicy,
    can_read_candidate,
    confirm_candidate,
    deduplicate_candidates,
    revoke_grant,
    search_candidates,
    share_candidate,
    trigger_candidates,
)


def draft_payload():
    return {
        "tool_id": "scanpy",
        "tool_version": "1.0.0",
        "code_digest": "sha256:abc",
        "docs_snapshot": {"tool_id": "scanpy", "tool_version": "1.0.0"},
        "inspection": {
            "memory": {
                "scheme": "tool_inspector_memory_v1",
                "semantic": [],
                "episodic": {"episode_id": "insp_123", "status": "draft_pending_review"},
                "procedural": [],
            }
        },
    }


class InspectionMemoryPureTest(unittest.TestCase):
    def test_dependency_hash_is_stable_and_sensitive(self):
        first = dependency_hash(draft_payload())
        second = dependency_hash(dict(draft_payload()))
        self.assertEqual(first, second)
        changed = draft_payload()
        changed["code_digest"] = "sha256:def"
        self.assertNotEqual(first, dependency_hash(changed))
        docs_changed = draft_payload()
        docs_changed["docs_snapshot"]["doc_version"] = "2.0"
        self.assertNotEqual(first, dependency_hash(docs_changed))
        sources_changed = draft_payload()
        sources_changed["inspection"]["memory"]["episodic"]["source_digests"] = [
            {"kind": "python_argparse", "sha256": "source-b", "size": 1},
        ]
        self.assertNotEqual(first, dependency_hash(sources_changed))

    def test_failure_cause_validation(self):
        self.assertEqual(validate_failure_cause("doc_conflict"), "doc_conflict")
        self.assertEqual(validate_failure_cause(""), "")
        with self.assertRaises(InspectionMemoryError):
            validate_failure_cause("not_a_cause")

    def test_stale_check(self):
        episode = {"dependency_hash": "h1"}
        self.assertFalse(is_episode_stale(episode, "h1"))
        self.assertTrue(is_episode_stale(episode, "h2"))

    def test_skill_sources_must_be_real_rejected_same_tool_episodes(self):
        rows = [{
            "workspace_id": "ws_1", "episode_id": "e1",
            "tool_id": "scanpy", "tool_version": "1.0.0", "status": "rejected",
        }]
        validate_skill_source_episodes(
            ["e1"], rows, workspace_id="ws_1",
            tool_id="scanpy", tool_version="1.0.0",
        )
        with self.assertRaises(InspectionMemoryError) as missing:
            validate_skill_source_episodes(
                ["missing"], rows, workspace_id="ws_1",
                tool_id="scanpy", tool_version="1.0.0",
            )
        self.assertEqual(missing.exception.code, "source_episode_not_found")
        reviewed = [{**rows[0], "status": "reviewed"}]
        with self.assertRaises(InspectionMemoryError) as not_rejected:
            validate_skill_source_episodes(
                ["e1"], reviewed, workspace_id="ws_1",
                tool_id="scanpy", tool_version="1.0.0",
            )
        self.assertEqual(not_rejected.exception.code, "source_episode_not_rejected")

    def test_skill_snapshot_requires_approval_and_hashes_rule(self):
        row = {
            "skill_id": "skill_1", "version": 1, "tool_id": "scanpy",
            "tool_version": "1.0.0", "skill_kind": "failure_cause_check",
            "rule": {"critical_parameters": ["min_genes"]}, "status": "approved",
            "source_episode_ids": ["e1"], "evidence_refs": ["ev1"],
            "approved_by": "u1", "approved_at": "2026-12-26T00:00:00Z",
        }
        snapshot = skill_snapshot(row)
        self.assertTrue(snapshot["rule_hash"].startswith("sha256:"))
        self.assertTrue(snapshot["snapshot_hash"].startswith("sha256:"))
        with self.assertRaises(SkillBindingError) as ctx:
            skill_snapshot({**row, "status": "candidate"})
        self.assertEqual(ctx.exception.code, "skill_not_approved")

    def test_upgrade_proposal_reports_rule_diff_and_human_confirmation(self):
        previous = {"skill_id": "skill_1", "version": 1, "rule": {"a": 1, "b": 2}}
        candidate = {"skill_id": "skill_1", "version": 2, "rule": {"a": 3, "c": 4}}
        proposal = build_upgrade_proposal(previous, candidate)
        self.assertEqual(proposal["status"], "pending_confirmation")
        self.assertTrue(proposal["requires_human"])
        self.assertEqual(proposal["diff"]["added"], ["c"])
        self.assertEqual(proposal["diff"]["removed"], ["b"])
        self.assertEqual(proposal["diff"]["changed"], ["a"])

    def test_resolve_skill_bindings_requires_approved_matching_skill(self):
        class Store:
            def __init__(self, row):
                self.row = row

            def get_skill(self, workspace_id, skill_id, version):
                return self.row if (skill_id, int(version)) == ("skill_1", 1) else None

        approved = {
            "skill_id": "skill_1", "version": 1, "tool_id": "scanpy",
            "tool_version": "1.0.0", "skill_kind": "failure_cause_check",
            "rule": {"a": 1}, "status": "approved",
        }
        bindings = resolve_skill_bindings(
            Store(approved), "ws_1", [{"skill_id": "skill_1", "version": 1}],
            tool_id="scanpy", tool_version="1.0.0",
        )
        self.assertEqual(bindings[0]["skill_id"], "skill_1")
        with self.assertRaises(SkillBindingError) as missing:
            resolve_skill_bindings(Store(None), "ws_1", [{"skill_id": "skill_1", "version": 1}])
        self.assertEqual(missing.exception.code, "skill_not_found")
        with self.assertRaises(SkillBindingError) as mismatch:
            resolve_skill_bindings(
                Store(approved), "ws_1", [{"skill_id": "skill_1", "version": 1}],
                tool_id="other",
            )
        self.assertEqual(mismatch.exception.code, "skill_tool_mismatch")


class KnowledgeSedimentationTest(unittest.TestCase):
    def test_trigger_requires_repeated_sources_and_stays_candidate(self):
        observations = [
            {"pattern": "qc_threshold", "kind": "skill", "text": "min reads", "source_ref": "run_1", "owner_id": "u1"},
            {"pattern": "qc_threshold", "kind": "skill", "text": "min reads", "source_ref": "run_2", "owner_id": "u1"},
        ]
        candidates = trigger_candidates(observations, policy=SedimentationPolicy(min_support=2))
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["status"], "candidate")
        self.assertTrue(candidates[0]["requires_human"])
        self.assertEqual(candidates[0]["support"], 2)
        self.assertEqual(len(trigger_candidates(observations[:1])), 0)
        confirmed = confirm_candidate(candidates[0], actor_id="u1", approved=True)
        self.assertEqual(confirmed["status"], "approved")
        with self.assertRaises(KnowledgeError) as ctx:
            confirm_candidate(candidates[0], actor_id="other", approved=True)
        self.assertEqual(ctx.exception.code, "owner_required")

    def test_dedup_merges_duplicate_candidates_with_provenance(self):
        left = {
            "candidate_id": "k1", "kind": "skill", "pattern": "qc",
            "structured": {"threshold": 10}, "text": "min reads 10",
            "source_refs": ["s1"], "evidence_refs": ["e1"], "support": 1,
        }
        right = {
            "candidate_id": "k2", "kind": "skill", "pattern": "qc",
            "structured": {"threshold": 10}, "text": "min reads 10",
            "source_refs": ["s2"], "evidence_refs": ["e2"], "support": 2,
        }
        merged = deduplicate_candidates([left, right])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["source_refs"], ["s1", "s2"])
        self.assertEqual(merged[0]["evidence_refs"], ["e1", "e2"])
        self.assertEqual(merged[0]["merged_from"], ["k2"])

    def test_cross_project_sharing_requires_owner_and_active_grant(self):
        candidate = {
            "candidate_id": "k1", "project_id": "p1", "owner_id": "u1",
            "text": "min reads 10", "structured": {"threshold": 10},
        }
        with self.assertRaises(KnowledgeError) as ctx:
            share_candidate(candidate, actor_id="u2", to_project_id="p2")
        self.assertEqual(ctx.exception.code, "owner_required")
        grant = share_candidate(candidate, actor_id="u1", to_project_id="p2")
        self.assertTrue(can_read_candidate(candidate, project_id="p2", grants=[grant]))
        self.assertFalse(can_read_candidate(candidate, project_id="p3", grants=[grant]))
        hits = search_candidates(
            [candidate], query_text="min reads", structured={"threshold": 10},
            project_id="p2", grants=[grant],
        )
        self.assertEqual(len(hits), 1)
        revoked = revoke_grant(grant, actor_id="u1")
        self.assertFalse(can_read_candidate(candidate, project_id="p2", grants=[revoked]))


class ToolInspectionMemoryRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_inspect_records_episode(self):
        draft = draft_payload()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspector") as inspector, \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store:
            inspector.return_value.inspect.return_value = draft
            store.return_value.record_episode.return_value = {"episode_id": "insp_123"}
            response = self.client.post("/api/bio/tool-contracts/inspect", json={"tool_id": "scanpy"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "inspection_draft_requires_human_review")
        self.assertEqual(response.json["episode"]["episode_id"], "insp_123")
        store.return_value.record_episode.assert_called_once_with("ws_1", "u1", draft)

    def test_list_and_get_episodes(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store:
            store.return_value.list_episodes.return_value = [{"episode_id": "insp_123"}]
            store.return_value.get_episode.return_value = {"episode_id": "insp_123"}
            listed = self.client.get("/api/bio/tool-inspections/episodes?tool_id=scanpy")
            detail = self.client.get("/api/bio/tool-inspections/episodes/insp_123")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json["episodes"][0]["episode_id"], "insp_123")
        self.assertEqual(detail.status_code, 200)
        store.return_value.list_episodes.assert_called_once_with(
            "ws_1", tool_id="scanpy", status="",
        )

    def test_episode_feedback_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post(
                "/api/bio/tool-inspections/episodes/insp_123/feedback",
                json={"outcome": "rejected", "cause": "doc_conflict"},
            )
        self.assertEqual(response.status_code, 403)

    def test_episode_feedback_rejects_non_draft_status(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store:
            store.return_value.record_feedback.side_effect = InspectionMemoryError(
                "feedback is only allowed for draft_pending_review episode: insp_123",
                "invalid_episode_status",
            )
            response = self.client.post(
                "/api/bio/tool-inspections/episodes/insp_123/feedback",
                json={"outcome": "rejected", "cause": "doc_conflict"},
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["code"], "invalid_episode_status")

    def test_episode_feedback_records_cause_and_review(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store, \
             mock.patch("routes.bio.BioCaseRegistry") as cases:
            store.return_value.record_feedback.return_value = {
                "episode_id": "insp_123", "status": "rejected", "failure_cause": "doc_conflict",
            }
            cases.return_value.add_review.return_value = {"review_id": "r1"}
            response = self.client.post(
                "/api/bio/tool-inspections/episodes/insp_123/feedback",
                json={"outcome": "rejected", "cause": "doc_conflict", "detail": "docs disagree"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["episode"]["failure_cause"], "doc_conflict")
        self.assertEqual(response.json["review"]["review_id"], "r1")
        store.return_value.record_feedback.assert_called_once_with(
            "ws_1", "u1", "insp_123",
            outcome="rejected", cause="doc_conflict", detail="docs disagree",
            evidence_refs=[],
        )
        self.assertEqual(cases.return_value.add_review.call_args.args[2]["verdict"], "refuted")

    def test_skill_proposal_and_review_requires_human(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store:
            store.return_value.propose_skill.return_value = {
                "skill_id": "skill_1", "version": 1, "status": "candidate",
            }
            proposed = self.client.post("/api/bio/tool-inspections/skills", json={
                "tool_id": "scanpy", "skill_kind": "check",
                "rule": {"kind": "collect_official_doc_evidence"},
                "source_episode_ids": ["insp_123"],
            })
        self.assertEqual(proposed.status_code, 201)
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            rejected = self.client.post(
                "/api/bio/tool-inspections/skills/skill_1/1/review",
                json={"decision": "approved"},
            )
        self.assertEqual(rejected.status_code, 403)
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolInspectionMemoryStore") as store, \
             mock.patch("routes.bio.BioCaseRegistry") as cases:
            store.return_value.review_skill.return_value = {
                "skill_id": "skill_1", "version": 1, "status": "approved",
            }
            cases.return_value.add_review.return_value = {"review_id": "r2"}
            approved = self.client.post(
                "/api/bio/tool-inspections/skills/skill_1/1/review",
                json={"decision": "approved", "reason": "reviewed"},
            )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json["skill"]["status"], "approved")
        self.assertEqual(cases.return_value.add_review.call_args.args[2]["verdict"], "supported")


if __name__ == "__main__":
    unittest.main()
