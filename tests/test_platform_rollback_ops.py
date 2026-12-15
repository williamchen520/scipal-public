"""K7.2: retire operations for rollback safety."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.experiments.tool_registry import ToolRegistry
from services.runtime.tool_releases import ToolReleaseError, ToolReleaseRegistry, require_runnable_tool
from tests.test_tool_releases import FakeDerivations, FakeTools, derivation, release_payload


class RetireServiceTest(unittest.TestCase):
    def test_release_retire_blocks_new_runs(self):
        registry = ToolReleaseRegistry(ToolRegistry(FakeTools()), FakeDerivations(derivation()))
        registry.create_from_derivation("ws_1", "u1", release_payload())
        registry.approve("ws_1", "human", "scanpy.qc", "1.0.0")
        row = registry.retire("ws_1", "human", "scanpy.qc", "1.0.0")
        self.assertEqual(row["release_status"], "retired")
        with self.assertRaises(ToolReleaseError):
            require_runnable_tool(row)

    def test_retire_unknown_release(self):
        registry = ToolReleaseRegistry(ToolRegistry(FakeTools()), FakeDerivations(derivation()))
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


if __name__ == "__main__":
    unittest.main()
