"""K7.2: retire operations for rollback safety."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.experiments.tool_registry import ToolRegistry
from services.governance.approvals import ApprovalRegistry
from services.runtime.tool_releases import (
    ToolReleaseError, ToolReleaseRegistry, require_runnable_tool, tool_release_digest,
)
from tests.test_tool_releases import FakeDerivations, FakeTools, derivation, release_payload
from tests.test_human_approvals import FakeStore


class RetireServiceTest(unittest.TestCase):
    def _approval(self, approvals, row, action):
        record = approvals.create(
            "ws_1", "human", action,
            target_type="tool_release",
            target_id=f"{row['tool_id']}@{row['version']}",
            target_digest=tool_release_digest(row),
        )
        return record.approval_id

    def test_release_retire_blocks_new_runs(self):
        approvals = ApprovalRegistry(FakeStore())
        registry = ToolReleaseRegistry(
            ToolRegistry(FakeTools()), FakeDerivations(derivation()), approvals=approvals,
        )
        freeze = approvals.create(
            "ws_1", "human", "code.derivation.freeze",
            target_type="code_derivation",
            target_id="deriv_1",
            target_digest="sha256:" + "e" * 64,
        )
        registry.create_from_derivation(
            "ws_1", "u1", {**release_payload(), "approval_id": freeze.approval_id},
        )
        draft = registry.get("ws_1", "scanpy.qc", "1.0.0")
        registry.approve(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=self._approval(approvals, draft, "tool.release.approve"),
        )
        approved = registry.get("ws_1", "scanpy.qc", "1.0.0")
        row = registry.retire(
            "ws_1", "human", "scanpy.qc", "1.0.0",
            approval_id=self._approval(approvals, approved, "tool.release.retire"),
        )
        self.assertEqual(row["release_status"], "retired")
        with self.assertRaises(ToolReleaseError):
            require_runnable_tool(row)

    def test_retire_unknown_release(self):
        registry = ToolReleaseRegistry(
            ToolRegistry(FakeTools()), FakeDerivations(derivation()),
            approvals=ApprovalRegistry(FakeStore()),
        )
        with self.assertRaises(ToolReleaseError) as ctx:
            registry.retire("ws_1", "human", "missing", "1.0.0")
        self.assertEqual(ctx.exception.code, "tool_release_not_found")


class RetireRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def test_contract_retire_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-contracts/tc_1/retire", json={})
        self.assertEqual(response.status_code, 403)

    def test_release_retire_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-releases/scanpy.qc/1.0.0/retire", json={})
        self.assertEqual(response.status_code, 403)

    def test_contract_and_release_retire(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolContractRegistry") as contracts, \
             mock.patch("routes.bio.ToolReleaseRegistry") as releases:
            contracts.return_value.retire.return_value = {
                "contract_id": "tc_1",
                "status": "retired",
            }
            releases.return_value.retire.return_value = {
                "tool_id": "scanpy.qc",
                "version": "1.0.0",
                "release_status": "retired",
            }
            contract_response = self.client.post(
                "/api/bio/tool-contracts/tc_1/retire", json={}
            )
            release_response = self.client.post(
                "/api/bio/tool-releases/scanpy.qc/1.0.0/retire",
                json={"approval_id": "appr_1"},
            )
        self.assertEqual(contract_response.status_code, 200)
        self.assertEqual(release_response.status_code, 200)
        self.assertEqual(release_response.json["release_status"], "retired")
        contracts.return_value.retire.assert_called_once_with("ws_1", "u1", "tc_1")
        releases.return_value.retire.assert_called_once_with(
            "ws_1",
            "u1",
            "scanpy.qc",
            "1.0.0",
            approval_id="appr_1",
            approval_scope="",
        )


if __name__ == "__main__":
    unittest.main()
