"""BioAgent code-authoring worker wiring tests."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        proposal_audit.assert_called_once()
        worker_audit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
