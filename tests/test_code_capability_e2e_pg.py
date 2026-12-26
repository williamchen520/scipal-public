"""E2E PostgreSQL audit sequence for the code capability chain."""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from tests.support.env_gate import env_gated
import uuid
from unittest import mock

from services.audit.chain import verify_workspace
from services.db.pg_pool import core_connection
from services.governance.approvals import ApprovalError, ApprovalRegistry
from services.runtime.code_attestation import proposal_sha256, sign_result
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.tool_releases import ToolReleaseRegistry, tool_release_digest


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class CodeCapabilityE2EPGTest(unittest.TestCase):
    def test_proposal_to_approved_release_audit_sequence(self) -> None:
        trust_root = mock.patch.dict(
            os.environ, {"SCIPAL_APPROVAL_TRUST_ROOT_KEY": "e2e-trust-root"},
        )
        trust_root.start()
        self.addCleanup(trust_root.stop)
        suffix = uuid.uuid4().hex[:8]
        workspace_id = f"ws_code_e2e_{suffix}"
        proposal_id = f"prop_e2e_{suffix}"
        derivation_id = f"deriv_{suffix}"
        tool_id = f"e2e_tool_{suffix}"
        version = "1.0.0"
        secret = "e2e-attestation-secret"

        with tempfile.TemporaryDirectory() as tmp:
            workspaces = CodeWorkspaceRegistry(root=tmp)
            workspace = workspaces.create_workspace(
                workspace_id, "e2e-human",
                {"base_snapshot_id": "snap_e2e", "base_tool_release": "scanpy@1.10.0"},
            )
            files = [{
                "path": "src/normalize.py",
                "content": "def normalize(x):\n    return x\n",
            }]
            candidate = workspaces.create_candidate_from_proposal(
                workspace_id,
                "e2e-human",
                workspace["code_workspace_id"],
                {"proposal_id": proposal_id, "summary": "add normalize", "files": files},
            )
            self.assertEqual(candidate["status"], "candidate")

            result = {
                "status": "passed",
                "exit_code": 0,
                "duration_seconds": 1.0,
                "test_module": "test_normalize",
                "image": "scipal-app:latest",
                "network": "none",
                "workspace": "read-only",
                "provenance": {
                    "proposal_sha256": proposal_sha256(files),
                    "image": "scipal-app:latest",
                    "image_id": "sha256:image",
                    "artifacts_sha256": "artifacts",
                },
            }
            result["attestation"] = sign_result(result, secret)
            attested = workspaces.record_test_attestation(
                workspace_id, candidate["derivation_id"], result, secret=secret,
            )
            self.assertEqual(attested["test_status"], "passed")

            approvals = ApprovalRegistry()
            current = workspaces.get_derivation(workspace_id, candidate["derivation_id"])
            freeze_approval = approvals.create(
                workspace_id, "e2e-human", "code.derivation.freeze",
                target_type="code_derivation",
                target_id=current["derivation_id"],
                target_digest=current["patch_hash"],
            )
            self.assertTrue(freeze_approval.signature.startswith("hmac-sha256:"))
            releases = ToolReleaseRegistry()
            draft = releases.create_from_derivation(workspace_id, "e2e-human", {
                "derivation_id": current["derivation_id"],
                "approval_id": freeze_approval.approval_id,
                "tool_id": tool_id,
                "version": version,
                "name": "e2e tool",
                "engine_ref": "local:e2e",
                "image_digest": "sha256:" + "a" * 64,
                "container_image": "registry.example/e2e@sha256:" + "a" * 64,
                "license": "MIT",
                "sbom": {"bomFormat": "CycloneDX", "components": []},
            })
            self.assertEqual(draft["release_status"], "draft")

            tool_approval = approvals.create(
                workspace_id, "e2e-human", "tool.release.approve",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(draft),
            )
            approved = releases.approve(
                workspace_id, "e2e-human", tool_id, version,
                approval_id=tool_approval.approval_id,
            )
            self.assertEqual(approved["release_status"], "approved")
            revocation = approvals.create(
                workspace_id, "e2e-human", "tool.release.retire",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(approved),
            )
            revoked = approvals.revoke(
                revocation.approval_id, "e2e-human", "e2e revocation",
            )
            self.assertEqual(revoked.state, "revoked")
            expiring = approvals.create(
                workspace_id, "e2e-human", "tool.release.approve",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(approved),
                ttl_seconds=1,
            )
            sweep_me = approvals.create(
                workspace_id, "e2e-human", "tool.release.approve",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(approved),
                ttl_seconds=1,
            )
            time.sleep(1.1)
            swept = approvals.sweep_expired(actor="approval-sweeper")
            self.assertIn(
                sweep_me.approval_id,
                [record.approval_id for record in swept],
            )
            with self.assertRaises(ApprovalError) as ctx:
                approvals.use(
                    expiring.approval_id,
                    workspace_id=workspace_id,
                    action="tool.release.approve",
                    target_type="tool_release",
                    target_id=f"{tool_id}@{version}",
                    target_digest=tool_release_digest(approved),
                )
            self.assertEqual(ctx.exception.code, "approval_expired")
            denied = approvals.create(
                workspace_id, "e2e-human", "tool.release.approve",
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(approved),
            )
            with self.assertRaises(ApprovalError) as ctx:
                approvals.use(
                    denied.approval_id,
                    workspace_id=workspace_id,
                    action="tool.release.approve",
                    target_type="tool_release",
                    target_id=f"{tool_id}@{version}",
                    target_digest="sha256:wrong",
                )
            self.assertEqual(ctx.exception.code, "approval_target_mismatch")

        with core_connection() as pg:
            chain = verify_workspace(pg, workspace_id)
            rows = pg.execute(
                "SELECT action,gate_status,rule_id FROM public.audit_events "
                "WHERE workspace_id=%s ORDER BY created_at,event_id",
                (workspace_id,),
            ).fetchall()

        actions = [str(row["action"]) for row in rows]
        for expected in (
            "code.workspace.created",
            "code.derivation.candidate_created",
            "code.derivation.test_attested",
            "human.approval.issued",
            "human.approval.used",
            "human.approval.revoked",
            "human.approval.expired",
            "human.approval.denied",
            "code.derivation.frozen",
            "tool.release.draft_created",
            "tool.release.gate_evaluated",
            "tool.release.approved",
        ):
            self.assertIn(expected, actions)
        self.assertTrue(chain["ok"], chain)
        gates = [row for row in rows if row["action"] == "tool.release.gate_evaluated"]
        self.assertTrue(any(row["gate_status"] == "PASS" for row in gates))
        self.assertTrue(any(row["gate_status"] == "NOT_APPLICABLE" for row in gates))


if __name__ == "__main__":
    unittest.main()
