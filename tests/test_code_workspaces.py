"""B6: code workspaces and candidate derivations."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.runtime.code_workspaces import (
    CodeWorkspaceError,
    CodeWorkspaceRegistry,
)


class FakeStore:
    def __init__(self):
        self.workspaces = {}
        self.derivations = {}

    def save_workspace(self, workspace, actor):
        row = workspace.to_dict()
        self.workspaces[(workspace.workspace_id, workspace.code_workspace_id)] = row
        return row

    def get_workspace(self, workspace_id, code_workspace_id):
        return self.workspaces.get((workspace_id, code_workspace_id))

    def list_workspaces(self, workspace_id):
        return [v for (ws, _id), v in self.workspaces.items() if ws == workspace_id]

    def save_derivation(self, derivation, actor):
        row = derivation.to_dict()
        self.derivations[(derivation.workspace_id, derivation.derivation_id)] = row
        return row

    def get_derivation(self, workspace_id, derivation_id):
        return self.derivations.get((workspace_id, derivation_id))


class CodeWorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = FakeStore()
        self.registry = CodeWorkspaceRegistry(self.store, root=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _workspace(self, **overrides):
        payload = {"base_snapshot_id": "snap_1", "base_tool_release": "scanpy@1.10.0"}
        payload.update(overrides)
        return self.registry.create_workspace("ws_1", "u1", payload)

    def test_create_workspace(self):
        row = self._workspace()
        self.assertTrue(row["code_workspace_id"].startswith("codews_"))
        path = Path(row["workspace_path"])
        self.assertTrue(path.is_dir())
        self.assertTrue((path / ".workspace.json").is_file())
        self.assertEqual(row["status"], "open")
        self.assertEqual(self.registry.get_workspace("ws_1", row["code_workspace_id"])["base_snapshot_id"], "snap_1")

    def test_create_workspace_requires_snapshot(self):
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_workspace("ws_1", "u1", {})
        self.assertEqual(ctx.exception.code, "invalid_request")

    def test_create_workspace_isolates_paths(self):
        first = self._workspace()
        second = self._workspace()
        self.assertNotEqual(first["workspace_path"], second["workspace_path"])
        self.assertTrue(Path(first["workspace_path"]).is_relative_to(Path(self.tmp.name)))

    def test_derivation_records_patch_and_tests(self):
        workspace = self._workspace()
        row = self.registry.create_derivation("ws_1", "u1", workspace["code_workspace_id"], {
            "patch": "--- a/a.py\n+++ b/a.py\n@@ -1 +1 +\n-x\n+y\n",
            "tests": [{"name": "test_qc", "status": "passed"}],
            "test_status": "passed",
            "sbom": {"bomFormat": "CycloneDX"},
            "notes": "modify QC rule",
        })
        self.assertEqual(row["status"], "candidate")
        self.assertTrue(row["patch_hash"].startswith("sha256:"))
        self.assertEqual(row["test_status"], "passed")
        self.assertEqual(row["base_snapshot_id"], "snap_1")
        self.assertEqual(self.registry.get_derivation("ws_1", row["derivation_id"])["status"], "candidate")

    def test_derivation_requires_patch_and_open_workspace(self):
        workspace = self._workspace()
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_derivation("ws_1", "u1", workspace["code_workspace_id"], {})
        self.assertEqual(ctx.exception.code, "patch_required")
        self.store.workspaces[("ws_1", workspace["code_workspace_id"])]["status"] = "sealed"
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_derivation("ws_1", "u1", workspace["code_workspace_id"], {"patch": "x"})
        self.assertEqual(ctx.exception.code, "workspace_closed")

    def test_derivation_does_not_create_tool_release(self):
        workspace = self._workspace()
        row = self.registry.create_derivation("ws_1", "u1", workspace["code_workspace_id"], {"patch": "x"})
        self.assertNotIn("tool_release_id", row)
        self.assertEqual(row["status"], "candidate")

    def test_candidate_from_proposal_is_untested(self):
        workspace = self._workspace()
        row = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"],
            {
                "proposal_id": "prop_1",
                "summary": "add normalize",
                "files": [{
                    "path": "src/a.py",
                    "content": "def normalize(x):\n    return x\n",
                }],
            },
            notes="candidate only",
        )
        self.assertEqual(row["status"], "candidate")
        self.assertEqual(row["test_status"], "not_run")
        self.assertEqual(row["tests"], [])
        self.assertTrue(row["patch_hash"].startswith("sha256:"))
        self.assertIn("prop_1", row["patch"])

    def test_candidate_from_invalid_proposal_is_rejected(self):
        workspace = self._workspace()
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_candidate_from_proposal(
                "ws_1", "u1", workspace["code_workspace_id"],
                {"files": [{"path": "../secret.py", "content": "x = 1\n"}]},
            )
        self.assertEqual(ctx.exception.code, "invalid_proposal")

    def test_migration_contains_workspace_contract(self):
        text = Path("deploy/sql/116_bio_code_workspaces.sql").read_text(encoding="utf-8")
        for field in ("code_workspaces", "code_derivations", "patch_hash", "test_status", "candidate"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
