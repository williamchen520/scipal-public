"""BioAgent real-service E2E: local code authoring -> workspace -> release -> audit.

Explicit PostgreSQL channel. The local provider is used with an injected
deterministic completion; DSH is not required.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
import uuid
from unittest import mock

from tests.support.env_gate import env_gated

from services.agents.bio_code import CodeAuthoringRequest
from services.agents.bio_code import LocalCodeAuthoringProvider
from services.agents.bio_code import build_code_authoring_provider
from services.audit.chain import verify_workspace
from services.db.pg_pool import core_connection
from services.governance.approvals import ApprovalRegistry
from services.runtime.code_attestation import proposal_sha256, sign_result
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.tool_releases import ToolReleaseRegistry, tool_release_digest


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


HITS = [{
    "unit_id": "u1",
    "symbol_name": "normalize",
    "path": "src/normalize.py",
    "start_line": 1,
    "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1",
    "package_version": "1.0",
}]


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class BioAgentRealServiceE2EPGTest(unittest.TestCase):
    def test_local_code_to_approved_release_and_audit(self) -> None:
        trust_root = mock.patch.dict(
            os.environ, {"SCIPAL_APPROVAL_TRUST_ROOT_KEY": "bioagent-e2e-root"},
        )
        trust_root.start()
        self.addCleanup(trust_root.stop)
        suffix = uuid.uuid4().hex[:8]
        workspace_id = f"ws_bioagent_e2e_{suffix}"
        tool_id = f"bioagent_local_{suffix}"
        version = "1.0.0"
        secret = "bioagent-e2e-attestation-secret"
        completion = json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/normalize.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "",
        }):
            provider = build_code_authoring_provider(
                lambda query, top_k: HITS,
                lambda system, user: completion,
            )
            self.assertIsInstance(provider, LocalCodeAuthoringProvider)
            proposal = provider.propose(CodeAuthoringRequest(
                task="add normalize",
                target_paths=("src/normalize.py",),
            ))
            self.assertEqual(proposal.provider, "local_model")
            files = [dict(item) for item in proposal.files]

            workspaces = CodeWorkspaceRegistry(root=tmp)
            workspace = workspaces.create_workspace(
                workspace_id, "bioagent-human",
                {"base_snapshot_id": "snap_bioagent", "base_tool_release": "scanpy@1.10.0"},
            )
            candidate = workspaces.create_candidate_from_proposal(
                workspace_id, "bioagent-human", workspace["code_workspace_id"],
                {"proposal_id": proposal.proposal_id, "summary": proposal.summary, "files": files},
            )
            self.assertEqual(candidate["status"], "candidate")

            result = {
                "status": "passed",
                "exit_code": 0,
                "duration_seconds": 0.1,
                "test_module": "test_normalize",
                "image": "scipal-app:latest",
                "network": "none",
                "workspace": "read-only",
                "provenance": {
                    "proposal_sha256": proposal_sha256(proposal.files),
                    "image": "scipal-app:latest",
                    "image_id": "sha256:image",
                    "artifacts_sha256": "artifacts",
                },
            }
            result["attestation"] = sign_result(result, secret)
            attested = workspaces.record_test_attestation(
                workspace_id, candidate["derivation_id"], result,
                secret=secret,
            )
            self.assertEqual(attested["test_status"], "passed")

            approvals = ApprovalRegistry()
            current = workspaces.get_derivation(workspace_id, candidate["derivation_id"])
            freeze = approvals.create(
                workspace_id, "bioagent-human", "code.derivation.freeze",
                target_type="code_derivation",
                target_id=current["derivation_id"],
                target_digest=current["patch_hash"],
            )
            releases = ToolReleaseRegistry()
            draft = releases.create_from_derivation(workspace_id, "bioagent-human", {
                "derivation_id": current["derivation_id"],
                "approval_id": freeze.approval_id,
                "tool_id": tool_id,
                "version": version,
                "name": "bioagent local tool",
                "engine_ref": "local:bioagent-e2e",
                "image_digest": "sha256:" + "a" * 64,
                "container_image": "registry.example/bioagent@sha256:" + "a" * 64,
                "license": "MIT",
                "sbom": {"bomFormat": "CycloneDX", "components": []},
            })
            self.assertEqual(draft["release_status"], "draft")

            tool_approval = approvals.create(
                workspace_id, "bioagent-human", "tool.release.approve",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(draft),
            )
            approved = releases.approve(
                workspace_id, "bioagent-human", tool_id, version,
                approval_id=tool_approval.approval_id,
            )
            self.assertEqual(approved["release_status"], "approved")

        with core_connection() as pg:
            chain = verify_workspace(pg, workspace_id)
            rows = pg.execute(
                "SELECT action FROM public.audit_events WHERE workspace_id=%s "
                "ORDER BY created_at,event_id",
                (workspace_id,),
            ).fetchall()
        actions = [str(row["action"]) for row in rows]
        for expected in (
            "code.workspace.created",
            "code.derivation.candidate_created",
            "code.derivation.test_attested",
            "human.approval.issued",
            "human.approval.used",
            "code.derivation.frozen",
            "tool.release.draft_created",
            "tool.release.approved",
        ):
            self.assertIn(expected, actions)
        self.assertTrue(chain["ok"], chain)


if __name__ == "__main__":
    unittest.main()
