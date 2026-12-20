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
from services.runtime.code_attestation import proposal_sha256, sign_result
from services.runtime.code_parameters import extract_from_files, extract_from_patch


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

    def update_derivation_test(self, workspace_id, derivation_id, test_status, tests, actor):
        row = self.derivations[(workspace_id, derivation_id)]
        row["test_status"] = test_status
        row["tests"] = tests
        return row

    def update_derivation_status(self, workspace_id, derivation_id, status, actor):
        row = self.derivations[(workspace_id, derivation_id)]
        row["status"] = status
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
            "sbom": {"bomFormat": "CycloneDX"},
            "notes": "modify QC rule",
        })
        self.assertEqual(row["status"], "candidate")
        self.assertTrue(row["patch_hash"].startswith("sha256:"))
        self.assertEqual(row["test_status"], "not_run")
        self.assertEqual(row["base_snapshot_id"], "snap_1")
        self.assertEqual(self.registry.get_derivation("ws_1", row["derivation_id"])["status"], "candidate")

    def test_derivation_requires_attestation_for_test_status(self):
        workspace = self._workspace()
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_derivation(
                "ws_1", "u1", workspace["code_workspace_id"],
                {"patch": "x", "test_status": "passed"},
            )
        self.assertEqual(ctx.exception.code, "test_status_attestation_required")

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
        self.assertIn("parameter_extraction", row["patch"])

    def test_candidate_records_parameter_digests_and_staleness(self):
        workspace = self._workspace()
        files = [{
            "path": "scripts/qc.py",
            "content": (
                "import argparse\n"
                "parser = argparse.ArgumentParser()\n"
                "parser.add_argument('--min-genes', type=int, default=200)\n"
                "parser.add_argument('--threads', type=int, default=4)\n"
            ),
        }]
        row = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"],
            {"proposal_id": "prop_digest", "files": files},
        )
        self.assertTrue(row["parameter_digest"].startswith("sha256:"))
        self.assertTrue(row["critical_parameter_digest"].startswith("sha256:"))
        self.assertTrue(row["runtime_parameter_digest"].startswith("sha256:"))
        self.assertTrue(row["code_digest"].startswith("sha256:"))
        self.assertTrue(row["environment_digest"].startswith("sha256:"))
        self.assertTrue(row["evidence_digest"].startswith("sha256:"))
        parameters = extract_from_files(files).to_dict()["parameters"]
        unchanged = self.registry.parameter_staleness(
            "ws_1", row["derivation_id"], parameters,
        )
        self.assertEqual(unchanged["status"], "current")
        changed = [dict(item, default=400 if item["name"] == "min_genes" else item["default"])
                   for item in parameters]
        stale = self.registry.parameter_staleness(
            "ws_1", row["derivation_id"], changed,
        )
        self.assertEqual(stale["status"], "stale")

    def test_candidate_from_invalid_proposal_is_rejected(self):
        workspace = self._workspace()
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.create_candidate_from_proposal(
                "ws_1", "u1", workspace["code_workspace_id"],
                {"files": [{"path": "../secret.py", "content": "x = 1\n"}]},
            )
        self.assertEqual(ctx.exception.code, "invalid_proposal")

    def test_candidate_uses_proposed_parameter_facts(self):
        workspace = self._workspace()
        files = [{"path": "docs/README.md", "content": "no flags here\n"}]
        proposal = {
            "proposal_id": "prop_inferred",
            "files": files,
            "parameters": [{
                "name": "threads",
                "default": 4,
                "type": "integer",
                "source": "llm",
                "origin": "inferred",
                "confidence": 0.4,
                "critical": False,
            }],
        }
        row = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"], proposal,
        )
        parameters = extract_from_patch(row["patch"]).to_dict()["parameters"]
        self.assertEqual(parameters[0]["name"], "threads")
        self.assertEqual(parameters[0]["origin"], "inferred")
        unchanged = self.registry.parameter_staleness(
            "ws_1", row["derivation_id"], parameters,
        )
        self.assertEqual(unchanged["status"], "current")

    def test_record_signed_test_attestation(self):
        workspace = self._workspace()
        proposal = {
            "proposal_id": "prop_attest",
            "files": [{"path": "src/a.py", "content": "x = 1\n"}],
        }
        candidate = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"], proposal,
        )
        result = {
            "status": "passed",
            "exit_code": 0,
            "duration_seconds": 1.2,
            "test_module": "test_proposal",
            "image": "scipal-app:latest",
            "network": "none",
            "workspace": "read-only",
            "provenance": {
                "proposal_sha256": proposal_sha256(proposal["files"]),
                "image": "scipal-app:latest",
                "image_id": "sha256:img",
                "artifacts_sha256": "abc",
            },
        }
        result["attestation"] = sign_result(result, "secret")
        row = self.registry.record_test_attestation(
            "ws_1", candidate["derivation_id"], result, secret="secret",
        )
        self.assertEqual(row["test_status"], "passed")
        self.assertEqual(row["tests"][0]["kind"], "sandbox")
        self.assertEqual(row["tests"][0]["attestation"]["alg"], "hmac-sha256")
        self.assertIn('"status":"passed"', row["tests"][0]["canonical_json"])
        self.assertEqual(len(row["tests"][0]["canonical_sha256"]), 64)

    def test_record_test_attestation_rejects_bad_signature(self):
        workspace = self._workspace()
        proposal = {
            "proposal_id": "prop_bad_signature",
            "files": [{"path": "src/a.py", "content": "x = 1\n"}],
        }
        candidate = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"], proposal,
        )
        result = {
            "status": "passed",
            "exit_code": 0,
            "test_module": "test_proposal",
            "image": "scipal-app:latest",
            "network": "none",
            "workspace": "read-only",
            "provenance": {"proposal_sha256": proposal_sha256(proposal["files"])},
        }
        result["attestation"] = sign_result(result, "wrong-secret")
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.record_test_attestation(
                "ws_1", candidate["derivation_id"], result, secret="secret",
            )
        self.assertEqual(ctx.exception.code, "invalid_attestation")

    def test_freeze_requires_passed_attestation(self):
        workspace = self._workspace()
        proposal = {
            "proposal_id": "prop_freeze",
            "files": [{"path": "src/a.py", "content": "x = 1\n"}],
        }
        candidate = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"], proposal,
        )
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.freeze_derivation("ws_1", "reviewer", candidate["derivation_id"])
        self.assertEqual(ctx.exception.code, "tests_not_passed")

    def test_freeze_blocks_unresolved_critical_parameters(self):
        workspace = self._workspace()
        proposal = {
            "proposal_id": "prop_unresolved",
            "files": [{
                "path": "scripts/qc.py",
                "content": (
                    "import argparse\n"
                    "parser = argparse.ArgumentParser()\n"
                    "parser.add_argument('--reference', required=True)\n"
                ),
            }],
        }
        candidate = self.registry.create_candidate_from_proposal(
            "ws_1", "u1", workspace["code_workspace_id"], proposal,
        )
        row = self.store.derivations[("ws_1", candidate["derivation_id"])]
        row["test_status"] = "passed"
        row["tests"] = [{"kind": "sandbox", "status": "passed"}]
        with self.assertRaises(CodeWorkspaceError) as ctx:
            self.registry.freeze_derivation("ws_1", "reviewer", candidate["derivation_id"])
        self.assertEqual(ctx.exception.code, "unresolved_critical_parameters")
        self.assertIn("reference", str(ctx.exception))

    def test_migration_contains_workspace_contract(self):
        text = Path("deploy/sql/116_bio_code_workspaces.sql").read_text(encoding="utf-8")
        for field in ("code_workspaces", "code_derivations", "patch_hash", "test_status", "candidate"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
