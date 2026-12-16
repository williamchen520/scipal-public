"""ToolInspector episodic memory, failure attribution and candidate skills."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.tool_inspection_memory import (
    InspectionMemoryError,
    dependency_hash,
    is_episode_stale,
    validate_failure_cause,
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

    def test_failure_cause_validation(self):
        self.assertEqual(validate_failure_cause("doc_conflict"), "doc_conflict")
        self.assertEqual(validate_failure_cause(""), "")
        with self.assertRaises(InspectionMemoryError):
            validate_failure_cause("not_a_cause")

    def test_stale_check(self):
        episode = {"dependency_hash": "h1"}
        self.assertFalse(is_episode_stale(episode, "h1"))
        self.assertTrue(is_episode_stale(episode, "h2"))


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


if __name__ == "__main__":
    unittest.main()
