"""PostgreSQL E2E for H5 materialization persistence and derived test evidence."""

from __future__ import annotations

import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from services.db.pg_pool import core_connection, harness_connection
from services.db.tenant_pilot import set_search_path
from services.harness.service import TrialService
from services.runtime.code_materializations import CodeMaterializationRegistry
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from tests.support.env_gate import env_gated
from tests.test_code_materializations import _bundle, _validation


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class CodeMaterializationPGTest(unittest.TestCase):
    def test_materialization_persists_validation_harness_and_freeze(self) -> None:
        suffix = uuid.uuid4().hex[:10]
        workspace_id = f"ws_h5_pg_{suffix}"
        trial_id = ""
        with tempfile.TemporaryDirectory(prefix="scipal-h5-pg-") as tmp:
            base = Path(tmp)
            workspaces = CodeWorkspaceRegistry(root=base / "workspaces")
            workspace = workspaces.create_workspace(
                workspace_id,
                "pg-human",
                {"base_snapshot_id": "snap_1"},
            )
            proposal = {
                "proposal_id": f"prop_{suffix}",
                "task": "add helper",
                "summary": "add helper",
                "base": {"library_id": "lib_1", "snapshot_id": "snap_1"},
                "changes": [{
                    "op": "add",
                    "path": "bio_demo/helper.py",
                    "content": "def helper():\n    return 1\n",
                }],
            }
            derivation = workspaces.create_candidate_from_patch_proposal(
                workspace_id,
                "pg-human",
                workspace["code_workspace_id"],
                proposal,
            )
            registry = CodeMaterializationRegistry(
                workspaces=workspaces,
                harness_service=TrialService(),
            )
            bundle = _bundle()

            def fake_materialize(
                _proposal, *, workspace_dir, bundle_path, **_kwargs
            ):
                Path(workspace_dir).mkdir(parents=True)
                Path(bundle_path).write_text("{}", encoding="utf-8")
                return {"workspace_path": str(workspace_dir), "bundle": bundle}

            try:
                with mock.patch.dict(os.environ, {
                    "SCIPAL_CODE_READ_DSN": "pg-probe",
                    "SCIPAL_SANDBOX_ATTESTATION_SECRET": "pg-secret",
                }), mock.patch(
                    "services.runtime.code_materializations.materialize_patch_proposal",
                    side_effect=fake_materialize,
                ):
                    materialized = registry.materialize(
                        workspace_id,
                        "pg-human",
                        derivation["derivation_id"],
                        {
                            "source_root": str(base / "source"),
                            "entrypoint": "bio_demo.cli:main",
                            "tests": ["tests/test_cli.py"],
                            "image": "scipal-app:latest",
                        },
                    )
                self.assertEqual(materialized["status"], "materialized")
                self.assertEqual(
                    registry.get(workspace_id, materialized["materialization_id"])
                    ["bundle_hash"],
                    bundle["bundle_hash"],
                )
                with mock.patch.dict(os.environ, {
                    "SCIPAL_SANDBOX_ATTESTATION_SECRET": "pg-secret",
                }), mock.patch(
                    "services.runtime.code_materializations.validate_bundle_in_sandbox",
                    return_value=_validation(bundle),
                ):
                    validated = registry.validate(
                        workspace_id,
                        "pg-human",
                        materialized["materialization_id"],
                    )
                    harnessed = registry.record_harness(
                        workspace_id,
                        "pg-human",
                        materialized["materialization_id"],
                    )
                self.assertEqual(validated["status"], "validated")
                self.assertEqual(validated["validation_status"], "passed")
                derived = workspaces.get_derivation(
                    workspace_id, derivation["derivation_id"]
                )
                self.assertEqual(derived["test_status"], "passed")
                self.assertEqual(derived["tests"][0]["kind"], "materialization")
                trial_id = harnessed["harness"]["trial_id"]
                self.assertEqual(harnessed["harness"]["status"], "passed")
                self.assertTrue(
                    harnessed["harness"]["comparison"]["materialization"]["same"]
                )
                frozen = workspaces.freeze_derivation(
                    workspace_id, "pg-reviewer", derivation["derivation_id"]
                )
                self.assertEqual(frozen["status"], "approved")
            finally:
                with core_connection() as pg:
                    set_search_path(pg, "public")
                    pg.execute(
                        "DELETE FROM code_materializations WHERE workspace_id=%s",
                        (workspace_id,),
                    )
                    pg.execute(
                        "DELETE FROM code_derivations WHERE workspace_id=%s",
                        (workspace_id,),
                    )
                    pg.execute(
                        "DELETE FROM code_workspaces WHERE workspace_id=%s",
                        (workspace_id,),
                    )
                if trial_id:
                    with harness_connection() as pg:
                        set_search_path(pg, "harness")
                        pg.execute(
                            "DELETE FROM harness.runs WHERE trial_id=%s",
                            (trial_id,),
                        )
                        pg.execute(
                            "DELETE FROM harness.trials WHERE trial_id=%s",
                            (trial_id,),
                        )


if __name__ == "__main__":
    unittest.main()
