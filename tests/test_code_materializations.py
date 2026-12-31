"""H5 main-chain: materialization persistence, signed validation and Harness evidence."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.sandbox_validation import SandboxValidationError
from services.harness.service import TrialService
from services.runtime.code_materializations import (
    CodeMaterializationError,
    CodeMaterializationRegistry,
)
from services.runtime.code_workspaces import (
    CodeWorkspaceError,
    CodeWorkspaceRegistry,
)
from tests.test_code_workspaces import FakeStore
from tests.test_harness_core import FakeStore as HarnessFakeStore


def _bundle() -> dict:
    return {
        "schema": "scipal.runnable_script_bundle.v1",
        "kind": "runnable_script_bundle",
        "bundle_id": "bundle_test12345678",
        "bundle_hash": "sha256:" + "a" * 64,
        "patch_hash": "sha256:" + "b" * 64,
        "package": {"name": "demo", "language": "python"},
        "base": {
            "library_id": "lib_1",
            "snapshot_id": "snap_1",
            "commit_sha": "abc",
            "package_version": "1.0.0",
        },
        "entrypoint": {
            "name": "demo",
            "target": "bio_demo.cli:main",
            "source": "pyproject.toml",
        },
        "entrypoint_status": "auto_single",
        "run_command": ["python", "-m", "bio_demo.cli"],
        "runnable": True,
        "tests": ["tests/test_cli.py"],
        "dependencies": [],
        "image": "scipal-app:latest",
        "image_digest": "",
        "files": [{
            "path": "bio_demo/cli.py",
            "sha256": "c" * 64,
            "size": 12,
            "status": "updated",
        }],
        "test_status": "not_run",
        "tests_executed": False,
        "execution_verified": False,
    }


def _validation(bundle: dict, *, status: str = "passed") -> dict:
    passed = status == "passed"
    return {
        "schema": "scipal.sandbox_validation.v1",
        "kind": "sandbox_validation",
        "status": status,
        "failure_code": "" if passed else "tests_failed",
        "failures": [] if passed else ["tests_failed"],
        "bundle_id": bundle["bundle_id"],
        "bundle_hash": bundle["bundle_hash"],
        "image": "scipal-app:latest",
        "image_id": "sha256:img",
        "dependencies": {
            "status": "not_applicable",
            "failure_code": "",
            "checked": [],
            "installed": {},
            "missing": [],
            "optional_skipped": [],
        },
        "entrypoint": {
            "status": "passed",
            "failure_code": "",
            "executed": True,
            "exit_code": 0,
            "stdout": "ENTRYPOINT_OK\n",
            "stderr": "",
            "command": ["python", "-m", "bio_demo.cli"],
        },
        "tests": {
            "status": "passed" if passed else "failed",
            "failure_code": "" if passed else "tests_failed",
            "executed": True,
            "exit_code": 0 if passed else 1,
            "stdout": "",
            "stderr": "Ran 1 test\n\nOK\n" if passed else "FAILED\n",
            "command": ["python", "-m", "unittest", "-v", "tests/test_cli.py"],
            "targets": ["tests/test_cli.py"],
        },
        "artifacts": [{
            "path": "artifact.txt",
            "sha256": "d" * 64,
            "size": 3,
        }],
        "artifact_dir": "",
        "provenance": {
            "bundle_hash": bundle["bundle_hash"],
            "workspace_files_verified": True,
            "network": "none",
            "host_environment_passed": False,
            "artifact_sha256": "e" * 64,
            "entrypoint_executed": True,
            "tests_executed": True,
        },
    }


class FakeMaterializationStore:
    def __init__(self):
        self.records: dict[tuple[str, str], dict] = {}

    def save_materialization(self, record, actor):
        row = {
            **record,
            "created_at": "2026-12-28T00:00:00+00:00",
            "updated_at": "2026-12-28T00:00:00+00:00",
        }
        self.records[(record["workspace_id"], record["materialization_id"])] = row
        return row

    def get_materialization(self, workspace_id, materialization_id):
        return self.records.get((workspace_id, materialization_id))

    def list_materializations(self, workspace_id, derivation_id):
        return [
            row for (ws, _id), row in self.records.items()
            if ws == workspace_id and row["derivation_id"] == derivation_id
        ]

    def update_validation(
        self, workspace_id, materialization_id, *, status, validation,
        validation_status, failure_code, validation_digest, actor,
    ):
        row = self.records[(workspace_id, materialization_id)]
        row.update({
            "status": status,
            "validation": validation,
            "validation_status": validation_status,
            "validation_failure_code": failure_code,
            "validation_digest": validation_digest,
        })
        return row

    def update_harness(self, workspace_id, materialization_id, *, harness, actor):
        row = self.records[(workspace_id, materialization_id)]
        row["harness"] = harness
        return row


class CodeMaterializationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.workspace_store = FakeStore()
        self.workspaces = CodeWorkspaceRegistry(self.workspace_store, root=self.base)
        self.workspace = self.workspaces.create_workspace(
            "ws_1", "human", {"base_snapshot_id": "snap_1"}
        )
        self.proposal = {
            "proposal_id": "prop_h5",
            "task": "add helper",
            "summary": "add helper",
            "base": {
                "library_id": "lib_1",
                "snapshot_id": "snap_1",
            },
            "changes": [{
                "op": "add",
                "path": "bio_demo/helper.py",
                "content": "def helper():\n    return 1\n",
            }],
        }
        self.derivation = self.workspaces.create_candidate_from_patch_proposal(
            "ws_1", "human", self.workspace["code_workspace_id"], self.proposal
        )
        self.material_store = FakeMaterializationStore()
        self.harness_store = HarnessFakeStore()
        self.harness = TrialService(self.harness_store)
        self.registry = CodeMaterializationRegistry(
            self.material_store, self.workspaces, self.harness
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _materialize(self):
        bundle = _bundle()

        def fake_materialize(
            proposal, *, source_root, workspace_dir, bundle_path, **kwargs
        ):
            Path(workspace_dir).mkdir(parents=True)
            Path(bundle_path).write_text("{}", encoding="utf-8")
            return {"workspace_path": str(workspace_dir), "bundle": bundle}

        with mock.patch.dict(os.environ, {"SCIPAL_CODE_READ_DSN": "dsn"}), \
             mock.patch(
                 "services.runtime.code_materializations.materialize_patch_proposal",
                 side_effect=fake_materialize,
             ):
            row = self.registry.materialize(
                "ws_1", "human", self.derivation["derivation_id"],
                {
                    "source_root": str(self.base / "source"),
                    "entrypoint": "bio_demo.cli:main",
                    "tests": ["tests/test_cli.py"],
                    "image": "scipal-app:latest",
                },
            )
        return row, bundle

    def test_create_h5_candidate_and_materialize_records_bundle(self):
        candidate = self.workspaces.get_derivation(
            "ws_1", self.derivation["derivation_id"]
        )
        self.assertEqual(candidate["test_status"], "not_run")
        self.assertEqual(candidate["status"], "candidate")
        self.assertIn('"changes"', candidate["patch"])
        row, bundle = self._materialize()
        self.assertEqual(row["status"], "materialized")
        self.assertEqual(row["bundle_hash"], bundle["bundle_hash"])
        self.assertEqual(row["bundle_id"], bundle["bundle_id"])
        self.assertEqual(row["source_root"], str((self.base / "source").resolve()))
        self.assertTrue(Path(row["workspace_path"]).is_dir())
        self.assertTrue(Path(row["bundle_path"]).is_file())
        self.assertEqual(self.registry.list_for_derivation(
            "ws_1", self.derivation["derivation_id"]
        )[0]["materialization_id"], row["materialization_id"])

    def test_h5_candidate_requires_matching_workspace_snapshot(self):
        proposal = {
            "base": {"library_id": "lib_1", "snapshot_id": "snap_other"},
            "changes": [{
                "op": "add", "path": "a.py", "content": "x = 1\n",
            }],
        }
        with self.assertRaises(CodeWorkspaceError) as caught:
            self.workspaces.create_candidate_from_patch_proposal(
                "ws_1", "human", self.workspace["code_workspace_id"], proposal
            )
        self.assertEqual(caught.exception.code, "base_snapshot_mismatch")

    def test_materialize_requires_h5_patch_source_and_dsn(self):
        full = self.workspaces.create_candidate_from_proposal(
            "ws_1", "human", self.workspace["code_workspace_id"],
            {"proposal_id": "p2", "files": [{"path": "a.py", "content": "x=1\n"}]},
        )
        with self.assertRaises(CodeMaterializationError) as caught:
            self.registry.materialize(
                "ws_1", "human", full["derivation_id"],
                {"source_root": str(self.base)},
            )
        self.assertEqual(caught.exception.code, "not_materialization_patch")
        with mock.patch.dict(os.environ, {
            "SCIPAL_CODE_READ_DSN": "", "SCIPAL_CODE_DSN": "",
        }):
            with self.assertRaises(CodeMaterializationError) as caught:
                self.registry.materialize(
                    "ws_1", "human", self.derivation["derivation_id"],
                    {"source_root": str(self.base)},
                )
        self.assertEqual(caught.exception.code, "code_snapshot_dsn_required")

    def test_materialize_cleans_outputs_when_store_fails(self):
        def fail(_record, _actor):
            raise RuntimeError("db failed")

        def fake_materialize(
            proposal, *, workspace_dir, bundle_path, **kwargs
        ):
            Path(workspace_dir).mkdir(parents=True)
            Path(bundle_path).write_text("{}", encoding="utf-8")
            return {"workspace_path": str(workspace_dir), "bundle": _bundle()}

        self.material_store.save_materialization = fail
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_READ_DSN": "dsn"}), \
             mock.patch(
                 "services.runtime.code_materializations.materialize_patch_proposal",
                 side_effect=fake_materialize,
             ):
            with self.assertRaises(RuntimeError):
                self.registry.materialize(
                    "ws_1", "human", self.derivation["derivation_id"],
                    {"source_root": str(self.base / "source")},
                )
        material_root = Path(self.workspace["workspace_path"]) / "materializations"
        self.assertEqual(list(material_root.iterdir()), [])

    def test_validate_signs_evidence_and_unlocks_freeze(self):
        row, bundle = self._materialize()
        validation = _validation(bundle)
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "secret",
        }), mock.patch(
            "services.runtime.code_materializations.validate_bundle_in_sandbox",
            return_value=validation,
        ):
            result = self.registry.validate(
                "ws_1", "human", row["materialization_id"], {"timeout": 30}
            )
        self.assertEqual(result["status"], "validated")
        self.assertEqual(result["validation_status"], "passed")
        self.assertTrue(result["validation_digest"])
        self.assertTrue(result["validation"]["attestation"]["signature"])
        derivation = self.workspaces.get_derivation(
            "ws_1", self.derivation["derivation_id"]
        )
        self.assertEqual(derivation["test_status"], "passed")
        self.assertEqual(derivation["tests"][0]["kind"], "materialization")
        self.assertEqual(
            derivation["tests"][0]["bundle_hash"], bundle["bundle_hash"]
        )
        frozen = self.workspaces.freeze_derivation(
            "ws_1", "reviewer", self.derivation["derivation_id"]
        )
        self.assertEqual(frozen["status"], "approved")

    def test_validation_failure_records_failed_test_and_blocks_freeze(self):
        row, bundle = self._materialize()
        validation = _validation(bundle, status="failed")
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "secret",
        }), mock.patch(
            "services.runtime.code_materializations.validate_bundle_in_sandbox",
            return_value=validation,
        ):
            result = self.registry.validate("ws_1", "human", row["materialization_id"])
        self.assertEqual(result["status"], "validation_failed")
        self.assertEqual(result["validation_failure_code"], "tests_failed")
        derivation = self.workspaces.get_derivation(
            "ws_1", self.derivation["derivation_id"]
        )
        self.assertEqual(derivation["test_status"], "failed")
        with self.assertRaises(CodeWorkspaceError) as caught:
            self.workspaces.freeze_derivation(
                "ws_1", "reviewer", self.derivation["derivation_id"]
            )
        self.assertEqual(caught.exception.code, "tests_not_passed")

    def test_preflight_error_is_recorded_without_fake_attestation(self):
        row, _bundle = self._materialize()
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "secret",
        }), mock.patch(
            "services.runtime.code_materializations.validate_bundle_in_sandbox",
            side_effect=SandboxValidationError(
                "workspace_file_hash_mismatch", "changed"
            ),
        ):
            result = self.registry.validate("ws_1", "human", row["materialization_id"])
        self.assertEqual(result["status"], "validation_failed")
        self.assertEqual(result["validation_failure_code"], "workspace_file_hash_mismatch")
        self.assertEqual(result["validation_digest"], "")
        derivation = self.workspaces.get_derivation(
            "ws_1", self.derivation["derivation_id"]
        )
        self.assertEqual(derivation["test_status"], "not_run")

    def test_validate_requires_attestation_secret(self):
        row, _bundle = self._materialize()
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "",
        }):
            with self.assertRaises(CodeMaterializationError) as caught:
                self.registry.validate("ws_1", "human", row["materialization_id"])
        self.assertEqual(caught.exception.code, "attestation_secret_required")

    def test_harness_evidence_uses_recorded_validation_and_replays(self):
        row, bundle = self._materialize()
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "secret",
        }), mock.patch(
            "services.runtime.code_materializations.validate_bundle_in_sandbox",
            return_value=_validation(bundle),
        ):
            self.registry.validate("ws_1", "human", row["materialization_id"])
            result = self.registry.record_harness(
                "ws_1", "human", row["materialization_id"]
            )
        harness = result["harness"]
        self.assertEqual(harness["status"], "passed")
        self.assertTrue(harness["run_id"])
        self.assertTrue(harness["replay_run_id"])
        self.assertTrue(all(item["passed"] for item in harness["assertions"]))
        self.assertTrue(harness["comparison"]["materialization"]["same"])
        self.assertEqual(
            harness["evidence_source"], "recorded_sandbox_validation"
        )

    def test_harness_requires_passed_validation(self):
        row, _bundle = self._materialize()
        with self.assertRaises(CodeMaterializationError) as caught:
            self.registry.record_harness("ws_1", "human", row["materialization_id"])
        self.assertEqual(caught.exception.code, "validation_not_passed")

    def test_harness_rejects_tampered_validation_record(self):
        row, bundle = self._materialize()
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "secret",
        }), mock.patch(
            "services.runtime.code_materializations.validate_bundle_in_sandbox",
            return_value=_validation(bundle),
        ):
            self.registry.validate("ws_1", "human", row["materialization_id"])
            stored = self.material_store.get_materialization(
                "ws_1", row["materialization_id"]
            )
            stored["validation"]["tests"]["status"] = "passed"
            stored["validation"]["entrypoint"]["exit_code"] = 9
            with self.assertRaises(CodeMaterializationError) as caught:
                self.registry.record_harness(
                    "ws_1", "human", row["materialization_id"]
                )
        self.assertEqual(caught.exception.code, "invalid_attestation")

    def test_migration_contains_materialization_contract(self):
        text = Path("deploy/sql/150_code_materializations.sql").read_text(
            encoding="utf-8"
        )
        for field in (
            "code_materializations", "bundle_hash", "patch_hash",
            "workspace_path", "validation_json", "harness_json",
        ):
            self.assertIn(field, text)
