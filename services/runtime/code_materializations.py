"""H5 main-chain: persist materialization, signed validation and Harness evidence."""
from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from code_rag.full_file import CodeFileError
from code_rag.materializer import MaterializationError, materialize_patch_proposal
from code_rag.patch_proposal import PatchProposalError
from code_rag.sandbox_validation import (
    SandboxValidationError,
    validate_bundle_in_sandbox,
)
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event
from services.harness.adapters import MaterializationAdapter
from services.harness.contracts import HarnessError, TrialSpec
from services.harness.materialization import materialization_assertions
from services.harness.service import TrialService
from services.runtime.code_attestation import (
    attestation_key_id,
    attestation_secret,
    materialization_result_sha256,
    sign_materialization_result,
    verify_materialization_result,
)
from services.runtime.code_workspaces import (
    CodeWorkspaceError,
    CodeWorkspaceRegistry,
)


class CodeMaterializationError(ValueError):
    def __init__(self, message: str, code: str = "materialization_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _code_dsn_configured() -> bool:
    return bool(
        os.environ.get("SCIPAL_CODE_READ_DSN", "").strip()
        or os.environ.get("SCIPAL_CODE_DSN", "").strip()
    )


def _patch_proposal(derivation: dict[str, Any]) -> dict[str, Any]:
    try:
        proposal = json.loads(str(derivation.get("patch") or ""))
    except (TypeError, ValueError) as exc:
        raise CodeMaterializationError(
            "derivation patch is not an H5 patch proposal",
            "not_materialization_patch",
        ) from exc
    if (
        not isinstance(proposal, dict)
        or not isinstance(proposal.get("base"), dict)
        or not isinstance(proposal.get("changes"), list)
    ):
        raise CodeMaterializationError(
            "derivation patch is not an H5 patch proposal",
            "not_materialization_patch",
        )
    return proposal


def _assertion_rows(assertions: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "kind": item.kind,
            "passed": bool(item.passed),
            "reason": item.reason,
        }
        for item in assertions
    ]


class CodeMaterializationStore(Protocol):
    def save_materialization(self, record: dict[str, Any], actor: str) -> dict[str, Any]: ...
    def get_materialization(self, workspace_id: str, materialization_id: str) -> dict[str, Any] | None: ...
    def list_materializations(self, workspace_id: str, derivation_id: str) -> list[dict[str, Any]]: ...
    def update_validation(
        self,
        workspace_id: str,
        materialization_id: str,
        *,
        status: str,
        validation: dict[str, Any],
        validation_status: str,
        failure_code: str,
        validation_digest: str,
        actor: str,
    ) -> dict[str, Any]: ...
    def update_harness(
        self,
        workspace_id: str,
        materialization_id: str,
        *,
        harness: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]: ...


class PostgresCodeMaterializationStore:
    @staticmethod
    def _row(row: Any) -> dict[str, Any] | None:
        if row is None:
            return None
        value = dict(row)
        for key in ("created_at", "updated_at"):
            if value.get(key) is not None and hasattr(value[key], "isoformat"):
                value[key] = value[key].isoformat()
        for key in ("bundle", "validation", "harness"):
            raw = value.pop(f"{key}_json", None)
            if raw is not None:
                value[key] = raw
        return value

    def save_materialization(self, record: dict[str, Any], actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO code_materializations "
                "(workspace_id,materialization_id,code_workspace_id,derivation_id,"
                "base_snapshot_id,patch_hash,bundle_id,bundle_hash,workspace_path,bundle_path,"
                "source_root,bundle_json,status,validation_json,validation_status,"
                "validation_failure_code,validation_digest,harness_json,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s,%s,%s::jsonb,%s) "
                "ON CONFLICT (workspace_id, materialization_id) DO NOTHING "
                "RETURNING *",
                (
                    record["workspace_id"], record["materialization_id"],
                    record["code_workspace_id"], record["derivation_id"],
                    record.get("base_snapshot_id") or "", record["patch_hash"],
                    record.get("bundle_id") or "", record["bundle_hash"],
                    record["workspace_path"], record.get("bundle_path") or "",
                    record.get("source_root") or "",
                    json.dumps(record.get("bundle") or {}, ensure_ascii=False),
                    record.get("status") or "materialized",
                    json.dumps(record.get("validation") or {}, ensure_ascii=False),
                    record.get("validation_status") or "not_run",
                    record.get("validation_failure_code") or "",
                    record.get("validation_digest") or "",
                    json.dumps(record.get("harness") or {}, ensure_ascii=False),
                    actor,
                ),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=record["workspace_id"],
                    aggregate_type="code_materialization",
                    aggregate_id=record["materialization_id"],
                    action="code.materialization.created",
                    result="succeeded",
                    actor_id=actor,
                    metadata={
                        "derivation_id": record["derivation_id"],
                        "bundle_id": record.get("bundle_id") or "",
                        "bundle_hash": record["bundle_hash"],
                        "patch_hash": record["patch_hash"],
                        "status": record.get("status") or "materialized",
                    },
                ))
            pg.commit()
        if row:
            return self._row(row) or {}
        return self.get_materialization(
            str(record["workspace_id"]), str(record["materialization_id"])
        ) or {}

    def get_materialization(
        self, workspace_id: str, materialization_id: str
    ) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM code_materializations "
                "WHERE workspace_id=%s AND materialization_id=%s",
                (workspace_id, materialization_id),
            ).fetchone()
        return self._row(row)

    def list_materializations(
        self, workspace_id: str, derivation_id: str
    ) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM code_materializations "
                "WHERE workspace_id=%s AND derivation_id=%s "
                "ORDER BY created_at DESC",
                (workspace_id, derivation_id),
            ).fetchall()
        return [self._row(row) for row in rows if row]

    def update_validation(
        self,
        workspace_id: str,
        materialization_id: str,
        *,
        status: str,
        validation: dict[str, Any],
        validation_status: str,
        failure_code: str,
        validation_digest: str,
        actor: str,
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE code_materializations SET status=%s,validation_json=%s::jsonb,"
                "validation_status=%s,validation_failure_code=%s,validation_digest=%s,"
                "updated_at=now() WHERE workspace_id=%s AND materialization_id=%s "
                "RETURNING *",
                (
                    status,
                    json.dumps(validation, ensure_ascii=False),
                    validation_status, failure_code, validation_digest,
                    workspace_id, materialization_id,
                ),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=workspace_id,
                    aggregate_type="code_materialization",
                    aggregate_id=materialization_id,
                    action=(
                        "code.materialization.validated"
                        if validation_status == "passed"
                        else "code.materialization.validation_failed"
                    ),
                    result="succeeded",
                    actor_id=actor,
                    metadata={
                        "status": status,
                        "validation_status": validation_status,
                        "failure_code": failure_code,
                        "validation_digest": validation_digest,
                        "bundle_hash": str(row.get("bundle_hash") or ""),
                    },
                ))
            pg.commit()
        return self._row(row) or {}

    def update_harness(
        self,
        workspace_id: str,
        materialization_id: str,
        *,
        harness: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE code_materializations SET harness_json=%s::jsonb,updated_at=now() "
                "WHERE workspace_id=%s AND materialization_id=%s RETURNING *",
                (
                    json.dumps(harness, ensure_ascii=False),
                    workspace_id, materialization_id,
                ),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=workspace_id,
                    aggregate_type="code_materialization",
                    aggregate_id=materialization_id,
                    action="code.materialization.harness_recorded",
                    result="succeeded",
                    actor_id=actor,
                    metadata={
                        "trial_id": str(harness.get("trial_id") or ""),
                        "run_id": str(harness.get("run_id") or ""),
                        "replay_run_id": str(harness.get("replay_run_id") or ""),
                        "status": str(harness.get("status") or ""),
                        "validation_digest": str(harness.get("validation_digest") or ""),
                    },
                ))
            pg.commit()
        return self._row(row) or {}


class CodeMaterializationRegistry:
    def __init__(
        self,
        store: CodeMaterializationStore | None = None,
        workspaces: CodeWorkspaceRegistry | None = None,
        harness_service: TrialService | None = None,
    ) -> None:
        self.store = store or PostgresCodeMaterializationStore()
        self.workspaces = workspaces or CodeWorkspaceRegistry()
        self.harness_service = harness_service

    def get(self, workspace_id: str, materialization_id: str) -> dict[str, Any] | None:
        return self.store.get_materialization(workspace_id, materialization_id)

    def list_for_derivation(
        self, workspace_id: str, derivation_id: str
    ) -> list[dict[str, Any]]:
        return self.store.list_materializations(workspace_id, derivation_id)

    def materialize(
        self,
        workspace_id: str,
        actor: str,
        derivation_id: str,
        payload: dict[str, Any],
        *,
        dsn: str | None = None,
    ) -> dict[str, Any]:
        derivation = self.workspaces.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeMaterializationError("code derivation not found", "derivation_not_found")
        if derivation.get("status") != "candidate":
            raise CodeMaterializationError("derivation is not a candidate", "derivation_not_candidate")
        proposal = _patch_proposal(derivation)
        code_workspace_id = str(derivation.get("code_workspace_id") or "")
        workspace = self.workspaces.get_workspace(workspace_id, code_workspace_id)
        if workspace is None:
            raise CodeMaterializationError("code workspace not found", "workspace_not_found")
        if workspace.get("status") != "open":
            raise CodeMaterializationError("code workspace is not open", "workspace_closed")
        source_root = str(payload.get("source_root") or "").strip()
        if not source_root:
            raise CodeMaterializationError("source_root is required", "source_root_required")
        if not (dsn or _code_dsn_configured()):
            raise CodeMaterializationError(
                "SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required",
                "code_snapshot_dsn_required",
            )
        materialization_id = "mat_" + uuid.uuid4().hex[:16]
        parent = Path(str(workspace.get("workspace_path") or "")).resolve() / "materializations"
        parent.mkdir(parents=True, exist_ok=True)
        materialized_workspace = parent / materialization_id
        bundle_path = parent / f"{materialization_id}.bundle.json"
        try:
            result = materialize_patch_proposal(
                proposal,
                source_root=Path(source_root).expanduser().resolve(),
                workspace_dir=materialized_workspace,
                dsn=dsn,
                entrypoint=payload.get("entrypoint"),
                run_command=payload.get("run_command"),
                tests=payload.get("tests") if isinstance(payload.get("tests"), list) else None,
                image=str(payload.get("image") or ""),
                image_digest=str(payload.get("image_digest") or ""),
                language=str(payload.get("language") or "auto"),
                bundle_path=bundle_path,
            )
        except (PatchProposalError, MaterializationError, CodeFileError) as exc:
            raise CodeMaterializationError(
                str(exc), str(getattr(exc, "code", "") or "materialization_failed")
            ) from exc
        bundle = result["bundle"]
        record = {
            "workspace_id": workspace_id,
            "materialization_id": materialization_id,
            "code_workspace_id": code_workspace_id,
            "derivation_id": derivation_id,
            "base_snapshot_id": str((bundle.get("base") or {}).get("snapshot_id") or ""),
            "patch_hash": str(bundle.get("patch_hash") or ""),
            "bundle_id": str(bundle.get("bundle_id") or ""),
            "bundle_hash": str(bundle.get("bundle_hash") or ""),
            "workspace_path": str(materialized_workspace),
            "bundle_path": str(bundle_path),
            "source_root": str(Path(source_root).expanduser().resolve()),
            "bundle": bundle,
            "status": "materialized",
            "validation": {},
            "validation_status": "not_run",
            "validation_failure_code": "",
            "validation_digest": "",
            "harness": {},
            "created_by": actor,
        }
        try:
            return self.store.save_materialization(record, actor)
        except Exception:
            shutil.rmtree(materialized_workspace, ignore_errors=True)
            bundle_path.unlink(missing_ok=True)
            raise

    def validate(
        self,
        workspace_id: str,
        actor: str,
        materialization_id: str,
        payload: dict[str, Any] | None = None,
        *,
        dsn: str | None = None,
    ) -> dict[str, Any]:
        record = self.store.get_materialization(workspace_id, materialization_id)
        if record is None:
            raise CodeMaterializationError(
                "code materialization not found", "materialization_not_found"
            )
        if record.get("status") == "rejected":
            raise CodeMaterializationError("materialization is rejected", "materialization_rejected")
        secret = attestation_secret()
        if not secret:
            raise CodeMaterializationError(
                "sandbox attestation secret not configured",
                "attestation_secret_required",
            )
        body = payload or {}
        try:
            timeout = max(1, min(int(body.get("timeout") or 120), 600))
        except (TypeError, ValueError) as exc:
            raise CodeMaterializationError("invalid validation timeout", "invalid_request") from exc
        try:
            validation = validate_bundle_in_sandbox(
                record["bundle"],
                record["workspace_path"],
                image=str(body.get("image") or ""),
                timeout=timeout,
                run_entrypoint=bool(body.get("run_entrypoint", True)),
                run_tests=bool(body.get("run_tests", True)),
                check_optional_dependencies=bool(
                    body.get("check_optional_dependencies", False)
                ),
            )
        except SandboxValidationError as exc:
            validation = {
                "schema": "scipal.sandbox_validation.v1",
                "kind": "sandbox_validation",
                "status": "failed",
                "failure_code": exc.code,
                "failures": [exc.code],
                "bundle_id": str(record.get("bundle_id") or ""),
                "bundle_hash": str(record.get("bundle_hash") or ""),
                "dependencies": {"status": "not_run"},
                "entrypoint": {"status": "not_run"},
                "tests": {"status": "not_run"},
                "artifacts": [],
                "provenance": {
                    "bundle_hash": str(record.get("bundle_hash") or ""),
                    "workspace_files_verified": False,
                },
                "error": str(exc)[:1000],
            }
            return self.store.update_validation(
                workspace_id, materialization_id,
                status="validation_failed",
                validation=validation,
                validation_status="failed",
                failure_code=exc.code,
                validation_digest="",
                actor=actor,
            )
        attestation = sign_materialization_result(
            validation,
            patch_hash=str(record.get("patch_hash") or ""),
            secret=secret,
            key_id=attestation_key_id(),
        )
        validation = {**validation, "attestation": attestation}
        digest = materialization_result_sha256(
            validation, patch_hash=str(record.get("patch_hash") or "")
        )
        try:
            self.workspaces.record_materialization_validation(
                workspace_id,
                str(record.get("derivation_id") or ""),
                validation,
                patch_hash=str(record.get("patch_hash") or ""),
                secret=secret,
            )
        except CodeWorkspaceError as exc:
            raise CodeMaterializationError(str(exc), exc.code) from exc
        status = "validated" if validation.get("status") == "passed" else "validation_failed"
        return self.store.update_validation(
            workspace_id, materialization_id,
            status=status,
            validation=validation,
            validation_status=str(validation.get("status") or "failed"),
            failure_code=str(validation.get("failure_code") or ""),
            validation_digest=digest,
            actor=actor,
        )

    def record_harness(
        self,
        workspace_id: str,
        actor: str,
        materialization_id: str,
    ) -> dict[str, Any]:
        record = self.store.get_materialization(workspace_id, materialization_id)
        if record is None:
            raise CodeMaterializationError(
                "code materialization not found", "materialization_not_found"
            )
        if record.get("validation_status") != "passed":
            raise CodeMaterializationError(
                "materialization validation must pass before Harness evidence",
                "validation_not_passed",
            )
        validation = record.get("validation") or {}
        bundle = record.get("bundle") or {}
        if not isinstance(validation, dict) or not isinstance(bundle, dict):
            raise CodeMaterializationError("invalid materialization record", "invalid_record")
        secret = attestation_secret()
        if not secret:
            raise CodeMaterializationError(
                "sandbox attestation secret not configured",
                "attestation_secret_required",
            )
        if not verify_materialization_result(
            validation,
            patch_hash=str(record.get("patch_hash") or ""),
            secret=secret,
        ):
            raise CodeMaterializationError(
                "invalid materialization attestation",
                "invalid_attestation",
            )
        files = [
            str(item.get("path") or "")
            for item in (bundle.get("files") or [])
            if isinstance(item, dict)
        ]
        entrypoint = bundle.get("entrypoint") if isinstance(bundle.get("entrypoint"), dict) else {}
        dependencies = validation.get("dependencies") if isinstance(validation.get("dependencies"), dict) else {}
        artifacts = [
            str(item.get("path") or "")
            for item in (validation.get("artifacts") or [])
            if isinstance(item, dict)
        ]
        assertions = materialization_assertions(
            files=files,
            entrypoint=str(entrypoint.get("target") or "") or None,
            dependencies=[str(item) for item in (dependencies.get("checked") or [])],
            artifacts=artifacts,
            artifact_mode="exact",
        )
        digest = str(record.get("validation_digest") or "")
        trial_id = f"h5mat_{materialization_id}_{digest[:12]}"
        trial = TrialSpec(
            trial_id,
            f"materialization {materialization_id}",
            fixture_ref=f"materialization:{materialization_id}",
            assertions=assertions,
        )
        adapter = MaterializationAdapter(
            loader=lambda _trial, _snapshot: {
                "bundle": bundle,
                "workspace_path": record.get("workspace_path") or "",
            },
            validator=lambda _bundle, _workspace, **_kwargs: validation,
        )
        service = self.harness_service or TrialService()
        try:
            execution = adapter.execute(trial)
            service.create_trial(trial)
            first_run = service.submit(trial.trial_id)
            first = service.execute(
                first_run.run_id, execution.actual, trace=execution.trace
            )
            replay = service.replay(first.run_id, execution.actual)
            comparison = service.compare(first.run_id, replay.run_id)
        except (HarnessError, RuntimeError, ValueError) as exc:
            raise CodeMaterializationError(
                f"Harness materialization evidence failed: {exc}",
                "harness_unavailable",
            ) from exc
        harness = {
            "status": (
                "passed"
                if first.status == "completed" and replay.status == "completed"
                else "failed"
            ),
            "trial_id": trial.trial_id,
            "run_id": first.run_id,
            "replay_run_id": replay.run_id,
            "assertions": _assertion_rows(first.assertions),
            "replay_assertions": _assertion_rows(replay.assertions),
            "comparison": comparison,
            "validation_digest": digest,
            "evidence_source": "recorded_sandbox_validation",
            "failure_stage": str(execution.actual.get("failure_stage") or ""),
        }
        return self.store.update_harness(
            workspace_id, materialization_id, harness=harness, actor=actor
        )
