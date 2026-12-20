"""BioAgent code-authoring worker wiring tests."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.runtime.code_attestation import proposal_sha256, sign_result
from services.scheduler import worker


HITS = [{
    "unit_id": "u1",
    "symbol_name": "normalize",
    "path": "src/a.py",
    "start_line": 1,
    "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1",
    "package_version": "1.0",
}]


class _FakeLLM:
    model = "local-test-model"

    def chat(self, system, user):
        return json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })


class BioCodeWorkerTest(unittest.TestCase):
    def _write(self, root: Path, rel: str, text: str) -> None:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _package(self, root: Path) -> None:
        self._write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        self._write(root, "LICENSE", "MIT License\nPermission is hereby granted, free of charge\n")
        self._write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        self._write(root, "src/bio_demo/core.py", "def run():\n    return 1\n")
        self._write(root, "tests/test_core.py", "def test_run():\n    assert True\n")

    def test_bio_code_author_uses_local_provider_without_dsh(self):
        with mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "",
        }), mock.patch(
            "services.scheduler.worker.create_llm_client",
            return_value=_FakeLLM(),
        ), mock.patch(
            "services.scheduler.worker._bio_code_search",
            return_value=lambda query, top_k: HITS,
        ):
            result = worker.execute_bio_code_author(
                {
                    "library_id": "lib_1",
                    "task": "add normalize",
                    "target_paths": ["src/a.py"],
                },
                task_id="task_1",
                run_id="run_1",
            )
        self.assertEqual(result["kind"], "bio_code_author")
        proposal = result["proposal"]
        self.assertEqual(proposal["provider"], "local_model")
        self.assertEqual(proposal["model"], "local-test-model")
        self.assertEqual(proposal["files"][0]["path"], "src/a.py")
        self.assertEqual(result["proposal_gate"]["status"], "passed")

    def test_bio_code_author_requires_task_and_library(self):
        with self.assertRaises(ValueError):
            worker.execute_bio_code_author(
                {"library_id": "lib_1"}, task_id="task_1",
            )
        with self.assertRaises(ValueError):
            worker.execute_bio_code_author(
                {"task": "add normalize"}, task_id="task_1",
            )

    def test_bio_code_author_carries_explicit_architecture_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "findings.json"
            artifact.write_text(json.dumps({
                "diagnostics": [{
                    "id": "ARCH-1", "code": "architecture/boundary",
                    "severity": "warning", "message": "boundary violation",
                }],
                "summary": {"warnings": 1},
            }), encoding="utf-8")
            with mock.patch.dict(os.environ, {
                "SCIPAL_BIO_CODE_PROVIDER": "",
                "SCIPAL_DSH_ACP_COMMAND": "",
            }), mock.patch(
                "services.scheduler.worker.create_llm_client",
                return_value=_FakeLLM(),
            ), mock.patch(
                "services.scheduler.worker._bio_code_search",
                return_value=lambda query, top_k: HITS,
            ):
                result = worker.execute_bio_code_author(
                    {
                        "library_id": "lib_1",
                        "task": "add normalize",
                        "target_paths": ["src/a.py"],
                        "base_snapshot": "snap_1",
                        "base_commit": "abc",
                        "architecture_diagnostics_artifact": str(artifact),
                    },
                    task_id="task_1",
                    run_id="run_1",
                )
        diagnostics = result["proposal"]["architecture_diagnostics"]
        self.assertTrue(diagnostics["available"])
        self.assertEqual(diagnostics["boundary_findings"], 1)
        self.assertEqual(diagnostics["snapshot_id"], "snap_1")

    def test_bio_code_author_accepts_full_proposal_gate_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base"
            self._package(base)
            (base / "LICENSE").unlink()
            candidate = root / "candidate"
            shutil.copytree(base, candidate)
            self._write(candidate, "LICENSE", "MIT License\nPermission is hereby granted, free of charge\n")
            self._write(candidate, "src/a.py", "def normalize(x):\n    return x\n")
            sandbox_result = {
                "status": "passed", "exit_code": 0, "duration_seconds": 0.1,
                "test_module": "tests.test_core", "image": "scipal-app:latest",
                "network": "none", "workspace": "read-only",
                "provenance": {
                    "proposal_sha256": proposal_sha256([{
                        "path": "src/a.py",
                        "content": "def normalize(x):\n    return x\n",
                    }]),
                },
            }
            sandbox_result["attestation"] = sign_result(sandbox_result, "test-secret")
            with mock.patch.dict(os.environ, {
                "SCIPAL_BIO_CODE_PROVIDER": "",
                "SCIPAL_DSH_ACP_COMMAND": "",
                "SCIPAL_SANDBOX_ATTESTATION_SECRET": "test-secret",
            }), mock.patch(
                "services.scheduler.worker.create_llm_client",
                return_value=_FakeLLM(),
            ), mock.patch(
                "services.scheduler.worker._bio_code_search",
                return_value=lambda query, top_k: HITS,
            ):
                result = worker.execute_bio_code_author(
                    {
                        "library_id": "lib_1",
                        "task": "add normalize",
                        "target_paths": ["src/a.py"],
                        "base_snapshot": "snap_1",
                        "proposal_gate": {
                            "package_root": str(base),
                            "candidate_root": str(candidate),
                            "tests": sandbox_result,
                            "golden": {"matched": True},
                        },
                    },
                    task_id="task_1",
                    run_id="run_1",
                )
        gate = result["proposal_gate"]
        self.assertEqual(gate["status"], "passed")
        self.assertTrue(gate["promotion_ready"])
        self.assertEqual(gate["bio_rules"]["status"], "passed")
        self.assertEqual(gate["compatibility"]["verdict"], "compatible")

    def test_bio_code_author_records_attested_tests_on_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base"
            self._package(base)
            candidate = root / "candidate"
            shutil.copytree(base, candidate)
            self._write(candidate, "src/a.py", "def normalize(x):\n    return x\n")
            sandbox_result = {
                "status": "passed", "exit_code": 0, "duration_seconds": 0.1,
                "test_module": "tests.test_core", "image": "scipal-app:latest",
                "network": "none", "workspace": "read-only",
                "provenance": {
                    "proposal_sha256": proposal_sha256([{
                        "path": "src/a.py",
                        "content": "def normalize(x):\n    return x\n",
                    }]),
                },
            }
            sandbox_result["attestation"] = sign_result(sandbox_result, "test-secret")
            with mock.patch.dict(os.environ, {
                "SCIPAL_BIO_CODE_PROVIDER": "",
                "SCIPAL_DSH_ACP_COMMAND": "",
                "SCIPAL_SANDBOX_ATTESTATION_SECRET": "test-secret",
            }), mock.patch(
                "services.scheduler.worker.create_llm_client",
                return_value=_FakeLLM(),
            ), mock.patch(
                "services.scheduler.worker._bio_code_search",
                return_value=lambda query, top_k: HITS,
            ), mock.patch(
                "services.scheduler.worker.CodeWorkspaceRegistry",
            ) as registry, mock.patch(
                "services.scheduler.worker.record_code_proposal_gate",
            ), mock.patch(
                "services.scheduler.worker.record_code_proposal_created",
            ), mock.patch(
                "services.scheduler.worker.record_bio_code_author_completed",
            ):
                registry.return_value.create_candidate_from_proposal.return_value = {
                    "derivation_id": "deriv_1", "status": "candidate",
                }
                registry.return_value.record_test_attestation.return_value = {
                    "derivation_id": "deriv_1", "test_status": "passed",
                }
                result = worker.execute_bio_code_author(
                    {
                        "library_id": "lib_1",
                        "task": "add normalize",
                        "target_paths": ["src/a.py"],
                        "base_snapshot": "snap_1",
                        "workspace_id": "ws_1",
                        "code_workspace_id": "cw_1",
                        "proposal_gate": {
                            "package_root": str(base),
                            "candidate_root": str(candidate),
                            "tests": sandbox_result,
                            "golden": {"matched": True},
                        },
                    },
                    task_id="task_1",
                    run_id="run_1",
                )
        self.assertEqual(result["derivation"]["test_status"], "passed")
        registry.return_value.record_test_attestation.assert_called_once_with(
            "ws_1", "deriv_1", sandbox_result,
        )

    def test_bio_code_author_runs_human_approved_sandbox(self):
        sandbox_result = {
            "status": "passed", "exit_code": 0, "duration_seconds": 0.1,
            "test_module": "tests.test_core", "image": "scipal-app:latest",
            "network": "none", "workspace": "read-only",
            "provenance": {
                "proposal_sha256": proposal_sha256([{
                    "path": "src/a.py",
                    "content": "def normalize(x):\n    return x\n",
                }]),
            },
        }
        sandbox_result["attestation"] = sign_result(sandbox_result, "test-secret")
        with mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "",
            "SCIPAL_SANDBOX_ATTESTATION_SECRET": "test-secret",
        }), mock.patch(
            "services.scheduler.worker.create_llm_client",
            return_value=_FakeLLM(),
        ), mock.patch(
            "services.scheduler.worker._bio_code_search",
            return_value=lambda query, top_k: HITS,
        ), mock.patch(
            "services.governance.approvals.ApprovalRegistry",
        ) as approvals, mock.patch(
            "services.runtime.sandbox_client.execute_proposal",
            return_value=sandbox_result,
        ) as execute, mock.patch(
            "services.scheduler.worker.record_code_proposal_gate",
        ), mock.patch(
            "services.scheduler.worker.record_code_proposal_created",
        ), mock.patch(
            "services.scheduler.worker.record_bio_code_author_completed",
        ):
            result = worker.execute_bio_code_author(
                {
                    "library_id": "lib_1",
                    "task": "add normalize",
                    "target_paths": ["src/a.py"],
                    "base_snapshot": "snap_1",
                    "workspace_id": "ws_1",
                    "proposal_gate": {
                        "sandbox": {
                            "approval_id": "appr_1",
                            "test_module": "tests.test_core",
                        },
                    },
                },
                task_id="task_1",
                run_id="run_1",
            )
        self.assertTrue(result["proposal_gate"]["tests"]["attested"])
        execute.assert_called_once()
        approvals.return_value.use.assert_called_once()

    def test_bio_code_author_can_create_workspace_candidate(self):
        with mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "",
        }), mock.patch(
            "services.scheduler.worker.create_llm_client",
            return_value=_FakeLLM(),
        ), mock.patch(
            "services.scheduler.worker._bio_code_search",
            return_value=lambda query, top_k: HITS,
        ), mock.patch(
            "services.scheduler.worker.CodeWorkspaceRegistry",
        ) as registry:
            with mock.patch(
                "services.scheduler.worker.record_code_proposal_gate",
            ) as gate_audit, mock.patch(
                "services.scheduler.worker.record_code_proposal_created",
            ) as proposal_audit, mock.patch(
                "services.scheduler.worker.record_bio_code_author_completed",
            ) as worker_audit:
                registry.return_value.create_candidate_from_proposal.return_value = {
                    "derivation_id": "deriv_1",
                    "status": "candidate",
                }
                result = worker.execute_bio_code_author(
                    {
                        "library_id": "lib_1",
                        "task": "add normalize",
                        "target_paths": ["src/a.py"],
                        "workspace_id": "ws_1",
                        "code_workspace_id": "cw_1",
                    },
                    task_id="task_1",
                    run_id="run_1",
                )
        self.assertEqual(result["derivation"]["derivation_id"], "deriv_1")
        registry.return_value.create_candidate_from_proposal.assert_called_once()
        gate_audit.assert_called_once()
        proposal_audit.assert_called_once()
        worker_audit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
