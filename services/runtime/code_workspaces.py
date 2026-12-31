"""B6: DSH code workspace and candidate derivation registry."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from code_rag.implement import validate_files
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event
from services.runtime.code_attestation import (
    attestation_secret,
    canonical_materialization_result,
    canonical_result,
    canonical_result_sha256,
    materialization_result_sha256,
    proposal_sha256_from_patch,
    verify_materialization_result,
    verify_result,
)
from services.runtime.code_parameters import (
    ParameterDigests,
    compare_parameter_digests,
    environment_code_digest,
    evidence_refs_digest,
    extraction_from_dicts,
    extract_from_files,
    extract_from_patch,
    files_code_digest,
    parameter_digests,
    unresolved_critical_from_patch,
)

WORKSPACE_ID_RE = re.compile(r"^codews_[a-z0-9]{6,40}$")
DERIVATION_ID_RE = re.compile(r"^deriv_[a-z0-9]{6,40}$")
PATCH_HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
STATUSES = {"open", "sealed", "rejected"}
TEST_STATUSES = {"passed", "failed", "not_run"}
DERIVATION_STATUSES = {"candidate", "approved", "rejected"}


class CodeWorkspaceError(ValueError):
    def __init__(self, message: str, code: str = "code_workspace_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace_root() -> Path:
    return Path(os.environ.get("SCIPAL_CODE_WORKSPACE_ROOT") or (Path.home() / ".scipal" / "code-workspaces")).expanduser().resolve()


@dataclass(frozen=True)
class CodeWorkspace:
    workspace_id: str
    code_workspace_id: str
    base_snapshot_id: str
    workspace_path: str
    base_tool_release: str = ""
    status: str = "open"
    created_by: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "code_workspace_id": self.code_workspace_id,
            "base_snapshot_id": self.base_snapshot_id,
            "base_tool_release": self.base_tool_release,
            "workspace_path": self.workspace_path,
            "status": self.status,
            "created_by": self.created_by,
        }


@dataclass(frozen=True)
class CodeDerivation:
    workspace_id: str
    derivation_id: str
    code_workspace_id: str
    base_snapshot_id: str
    patch_hash: str
    patch_text: str
    test_status: str
    tests: list[Any] = field(default_factory=list)
    sbom: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    base_tool_release: str = ""
    status: str = "candidate"
    created_by: str = ""
    parameter_digest: str = ""
    critical_parameter_digest: str = ""
    runtime_parameter_digest: str = ""
    code_digest: str = ""
    environment_digest: str = ""
    evidence_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "derivation_id": self.derivation_id,
            "code_workspace_id": self.code_workspace_id,
            "base_snapshot_id": self.base_snapshot_id,
            "base_tool_release": self.base_tool_release,
            "patch_hash": self.patch_hash,
            "patch": self.patch_text,
            "tests": self.tests,
            "test_status": self.test_status,
            "sbom": self.sbom,
            "notes": self.notes,
            "status": self.status,
            "created_by": self.created_by,
            "parameter_digest": self.parameter_digest,
            "critical_parameter_digest": self.critical_parameter_digest,
            "runtime_parameter_digest": self.runtime_parameter_digest,
            "code_digest": self.code_digest,
            "environment_digest": self.environment_digest,
            "evidence_digest": self.evidence_digest,
        }


class CodeWorkspaceStore(Protocol):
    def save_workspace(self, workspace: CodeWorkspace, actor: str) -> dict[str, Any]: ...
    def get_workspace(self, workspace_id: str, code_workspace_id: str) -> dict[str, Any] | None: ...
    def list_workspaces(self, workspace_id: str) -> list[dict[str, Any]]: ...
    def save_derivation(self, derivation: CodeDerivation, actor: str) -> dict[str, Any]: ...
    def list_derivations(self, workspace_id: str, code_workspace_id: str) -> list[dict[str, Any]]: ...
    def update_derivation_test(
        self,
        workspace_id: str,
        derivation_id: str,
        test_status: str,
        tests: list[dict[str, Any]],
        actor: str,
    ) -> dict[str, Any]: ...
    def update_derivation_status(
        self,
        workspace_id: str,
        derivation_id: str,
        status: str,
        actor: str,
    ) -> dict[str, Any]: ...
    def list_derivations(self, workspace_id: str, code_workspace_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM code_derivations WHERE workspace_id=%s AND code_workspace_id=%s ORDER BY created_at DESC",
                (workspace_id, code_workspace_id),
            ).fetchall()
        return [self._row(row) for row in rows if row]

    def get_derivation(self, workspace_id: str, derivation_id: str) -> dict[str, Any] | None: ...


class PostgresCodeWorkspaceStore:
    @staticmethod
    def _row(row) -> dict[str, Any] | None:
        if row is None:
            return None
        value = dict(row)
        for key in ("created_at", "updated_at"):
            if value.get(key) is not None and hasattr(value[key], "isoformat"):
                value[key] = value[key].isoformat()
        if "tests_json" in value:
            value["tests"] = value.pop("tests_json") or []
        if "sbom_json" in value:
            value["sbom"] = value.pop("sbom_json") or {}
        if "patch_text" in value:
            value["patch"] = value.pop("patch_text")
        return value

    def save_workspace(self, workspace: CodeWorkspace, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO code_workspaces "
                "(workspace_id,code_workspace_id,base_snapshot_id,base_tool_release,workspace_path,status,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (workspace_id,code_workspace_id) DO UPDATE SET "
                "base_tool_release=EXCLUDED.base_tool_release, status=EXCLUDED.status, updated_at=now() "
                "RETURNING *",
                (workspace.workspace_id, workspace.code_workspace_id, workspace.base_snapshot_id,
                 workspace.base_tool_release, workspace.workspace_path, workspace.status, actor),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=workspace.workspace_id,
                    aggregate_type="code_workspace",
                    aggregate_id=workspace.code_workspace_id,
                    action="code.workspace.created",
                    result="succeeded",
                    actor_id=actor,
                    metadata={
                        "base_snapshot_id": workspace.base_snapshot_id,
                        "base_tool_release": workspace.base_tool_release,
                        "status": workspace.status,
                    },
                ))
            pg.commit()
        return self._row(row) or {}

    def get_workspace(self, workspace_id: str, code_workspace_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM code_workspaces WHERE workspace_id=%s AND code_workspace_id=%s",
                (workspace_id, code_workspace_id),
            ).fetchone()
        return self._row(row)

    def list_workspaces(self, workspace_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM code_workspaces WHERE workspace_id=%s ORDER BY created_at DESC",
                (workspace_id,),
            ).fetchall()
        return [self._row(row) for row in rows if row]

    def save_derivation(self, derivation: CodeDerivation, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO code_derivations "
                "(workspace_id,derivation_id,code_workspace_id,base_snapshot_id,base_tool_release,"
                "patch_hash,patch_text,tests_json,test_status,sbom_json,notes,status,created_by,"
                "parameter_digest,critical_parameter_digest,runtime_parameter_digest,"
                "code_digest,environment_digest,evidence_digest) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (workspace_id,derivation_id) DO NOTHING RETURNING *",
                (derivation.workspace_id, derivation.derivation_id, derivation.code_workspace_id,
                 derivation.base_snapshot_id, derivation.base_tool_release, derivation.patch_hash,
                 derivation.patch_text, json.dumps(derivation.tests, ensure_ascii=False),
                 derivation.test_status, json.dumps(derivation.sbom, ensure_ascii=False),
                 derivation.notes, derivation.status, actor,
                 derivation.parameter_digest, derivation.critical_parameter_digest,
                 derivation.runtime_parameter_digest,
                 derivation.code_digest, derivation.environment_digest,
                 derivation.evidence_digest),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=derivation.workspace_id,
                    aggregate_type="code_derivation",
                    aggregate_id=derivation.derivation_id,
                    action="code.derivation.candidate_created",
                    result="succeeded",
                    actor_id=actor,
                    object_digest=derivation.patch_hash,
                    code_digest=derivation.code_digest or derivation.patch_hash,
                    parameter_digest=derivation.parameter_digest,
                    environment_digest=derivation.environment_digest,
                    metadata={
                        "code_workspace_id": derivation.code_workspace_id,
                        "test_status": derivation.test_status,
                        "status": derivation.status,
                        "critical_parameter_digest": derivation.critical_parameter_digest,
                        "runtime_parameter_digest": derivation.runtime_parameter_digest,
                        "evidence_digest": derivation.evidence_digest,
                    },
                ))
            pg.commit()
        return self._row(row) or {}

    def list_derivations(self, workspace_id: str, code_workspace_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM code_derivations WHERE workspace_id=%s AND code_workspace_id=%s ORDER BY created_at DESC",
                (workspace_id, code_workspace_id),
            ).fetchall()
        return [self._row(row) for row in rows if row]

    def get_derivation(self, workspace_id: str, derivation_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM code_derivations WHERE workspace_id=%s AND derivation_id=%s",
                (workspace_id, derivation_id),
            ).fetchone()
        return self._row(row)

    def update_derivation_test(
        self,
        workspace_id: str,
        derivation_id: str,
        test_status: str,
        tests: list[dict[str, Any]],
        actor: str,
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE code_derivations SET test_status=%s, tests_json=%s::jsonb "
                "WHERE workspace_id=%s AND derivation_id=%s AND status='candidate' RETURNING *",
                (test_status, json.dumps(tests, ensure_ascii=False), workspace_id, derivation_id),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=workspace_id,
                    aggregate_type="code_derivation",
                    aggregate_id=derivation_id,
                    action="code.derivation.test_attested",
                    result="succeeded",
                    actor_id=actor,
                    object_digest=str(row.get("patch_hash") or ""),
                    code_digest=str(row.get("code_digest") or row.get("patch_hash") or ""),
                    environment_digest=str(row.get("environment_digest") or ""),
                    parameter_digest=str(row.get("parameter_digest") or ""),
                    metadata={
                        "test_status": test_status,
                        "tests_count": len(tests),
                        "evidence_digest": str(row.get("evidence_digest") or ""),
                    },
                ))
            pg.commit()
        return self._row(row) or {}

    def update_derivation_status(
        self,
        workspace_id: str,
        derivation_id: str,
        status: str,
        actor: str,
    ) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE code_derivations SET status=%s "
                "WHERE workspace_id=%s AND derivation_id=%s AND status='candidate' RETURNING *",
                (status, workspace_id, derivation_id),
            ).fetchone()
            if row:
                append_audit(pg, new_event(
                    workspace_id=workspace_id,
                    aggregate_type="code_derivation",
                    aggregate_id=derivation_id,
                    action=(
                        "code.derivation.frozen"
                        if status == "approved"
                        else "code.derivation.rejected"
                    ),
                    result="succeeded",
                    actor_id=actor,
                    object_digest=str(row.get("patch_hash") or ""),
                    code_digest=str(row.get("code_digest") or row.get("patch_hash") or ""),
                    environment_digest=str(row.get("environment_digest") or ""),
                    parameter_digest=str(row.get("parameter_digest") or ""),
                    metadata={
                        "status": status,
                        "evidence_digest": str(row.get("evidence_digest") or ""),
                    },
                ))
            pg.commit()
        return self._row(row) or {}


class CodeWorkspaceRegistry:
    def __init__(self, store: CodeWorkspaceStore | None = None, root: str | Path | None = None) -> None:
        self.store = store or PostgresCodeWorkspaceStore()
        self.root = Path(root).expanduser().resolve() if root else workspace_root()

    def create_workspace(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not str(workspace_id or "").strip():
            raise CodeWorkspaceError("workspace_id is required", "invalid_request")
        snapshot = str(payload.get("base_snapshot_id") or "").strip()
        if not snapshot:
            raise CodeWorkspaceError("base_snapshot_id is required", "invalid_request")
        code_workspace_id = str(payload.get("code_workspace_id") or ("codews_" + uuid.uuid4().hex[:16]))
        if not WORKSPACE_ID_RE.match(code_workspace_id):
            raise CodeWorkspaceError("invalid code_workspace_id", "invalid_request")
        path = self.root / code_workspace_id
        path.mkdir(parents=True, exist_ok=False)
        workspace = CodeWorkspace(
            workspace_id=workspace_id,
            code_workspace_id=code_workspace_id,
            base_snapshot_id=snapshot,
            base_tool_release=str(payload.get("base_tool_release") or ""),
            workspace_path=str(path),
            status="open",
            created_by=actor,
        )
        try:
            row = self.store.save_workspace(workspace, actor)
        except Exception:
            shutil.rmtree(path, ignore_errors=True)
            raise
        (path / ".workspace.json").write_text(
            json.dumps(workspace.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return row or workspace.to_dict()

    def get_workspace(self, workspace_id: str, code_workspace_id: str) -> dict[str, Any] | None:
        return self.store.get_workspace(workspace_id, code_workspace_id)

    def list_workspaces(self, workspace_id: str) -> list[dict[str, Any]]:
        return self.store.list_workspaces(workspace_id)

    def create_derivation(
        self, workspace_id: str, actor: str, code_workspace_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        workspace = self.store.get_workspace(workspace_id, code_workspace_id)
        if workspace is None:
            raise CodeWorkspaceError("code workspace not found", "workspace_not_found")
        if workspace.get("status") != "open":
            raise CodeWorkspaceError("code workspace is not open", "workspace_closed")
        patch = str(payload.get("patch") or "")
        if not patch.strip():
            raise CodeWorkspaceError("patch is required", "patch_required")
        test_status = str(payload.get("test_status") or "not_run")
        if test_status not in TEST_STATUSES:
            raise CodeWorkspaceError("invalid test_status", "invalid_test_status")
        if test_status != "not_run":
            raise CodeWorkspaceError(
                "test_status passed/failed requires signed sandbox attestation",
                "test_status_attestation_required",
            )
        tests = payload.get("tests") if isinstance(payload.get("tests"), list) else []
        sbom = payload.get("sbom") if isinstance(payload.get("sbom"), dict) else {}
        stored_digests = ParameterDigests(
            parameter_digest=str(payload.get("parameter_digest") or ""),
            critical_parameter_digest=str(payload.get("critical_parameter_digest") or ""),
            runtime_parameter_digest=str(payload.get("runtime_parameter_digest") or ""),
        )
        if not stored_digests.parameter_digest:
            try:
                recovered = extract_from_patch(patch)
                stored_digests = parameter_digests(
                    item.to_dict() for item in recovered.parameters
                )
            except Exception:  # noqa: BLE001 - non-proposal patches have no parameter bundle
                stored_digests = ParameterDigests()
        code_digest = str(payload.get("code_digest") or "") or (
            "sha256:" + hashlib.sha256(patch.encode("utf-8")).hexdigest()
        )
        environment_digest = str(payload.get("environment_digest") or "")
        evidence_digest = str(payload.get("evidence_digest") or "")
        derivation = CodeDerivation(
            workspace_id=workspace_id,
            derivation_id=str(payload.get("derivation_id") or ("deriv_" + uuid.uuid4().hex[:16])),
            code_workspace_id=code_workspace_id,
            base_snapshot_id=str(workspace.get("base_snapshot_id") or ""),
            base_tool_release=str(workspace.get("base_tool_release") or ""),
            patch_hash="sha256:" + hashlib.sha256(patch.encode("utf-8")).hexdigest(),
            patch_text=patch,
            test_status=test_status,
            tests=tests,
            sbom=sbom,
            notes=str(payload.get("notes") or ""),
            status="candidate",
            created_by=actor,
            parameter_digest=stored_digests.parameter_digest,
            critical_parameter_digest=stored_digests.critical_parameter_digest,
            runtime_parameter_digest=stored_digests.runtime_parameter_digest,
            code_digest=code_digest,
            environment_digest=environment_digest,
            evidence_digest=evidence_digest,
        )
        return self.store.save_derivation(derivation, actor) or derivation.to_dict()

    def list_derivations(self, workspace_id: str, code_workspace_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM code_derivations WHERE workspace_id=%s AND code_workspace_id=%s ORDER BY created_at DESC",
                (workspace_id, code_workspace_id),
            ).fetchall()
        return [self._row(row) for row in rows if row]

    def create_candidate_from_proposal(
        self,
        workspace_id: str,
        actor: str,
        code_workspace_id: str,
        proposal: dict[str, Any],
        *,
        notes: str = "",
    ) -> dict[str, Any]:
        """Record a CodeProposal as an untested CodeWorkspace candidate.

        Proposal files are validated and normalized into a content-addressed
        source bundle. The derivation must remain test_status=not_run until a
        separate sandbox/test step attests results.
        """
        files = proposal.get("files") if isinstance(proposal, dict) else None
        if not isinstance(files, (list, tuple)) or not files:
            raise CodeWorkspaceError("proposal files are required", "proposal_required")
        errors = validate_files(files)
        if errors:
            raise CodeWorkspaceError("; ".join(errors), "invalid_proposal")
        normalized = sorted(
            ({"path": str(item["path"]), "content": str(item["content"])} for item in files),
            key=lambda item: item["path"],
        )
        proposal_parameters = proposal.get("parameters")
        if isinstance(proposal_parameters, (list, tuple)) and proposal_parameters:
            extraction = extraction_from_dicts(proposal_parameters)
        else:
            extraction = extract_from_files(normalized)
        digests = parameter_digests(item.to_dict() for item in extraction.parameters)
        environment = proposal.get("environment") if isinstance(proposal.get("environment"), dict) else {}
        evidence_refs = proposal.get("evidence_refs") or proposal.get("citations") or ()
        code_digest = str(proposal.get("code_digest") or files_code_digest(normalized))
        environment_digest = str(
            proposal.get("environment_digest") or environment_code_digest(environment)
        )
        evidence_digest = str(
            proposal.get("evidence_digest") or evidence_refs_digest(evidence_refs)
        )
        patch = json.dumps(
            {
                "proposal_id": str(proposal.get("proposal_id") or ""),
                "summary": str(proposal.get("summary") or ""),
                "files": normalized,
                "parameter_extraction": extraction.to_dict(),
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return self.create_derivation(
            workspace_id,
            actor,
            code_workspace_id,
            {
                "patch": patch,
                "test_status": "not_run",
                "tests": [],
                "notes": notes or str(proposal.get("note") or ""),
                "parameter_digest": digests.parameter_digest,
                "critical_parameter_digest": digests.critical_parameter_digest,
                "runtime_parameter_digest": digests.runtime_parameter_digest,
                "code_digest": code_digest,
                "environment_digest": environment_digest,
                "evidence_digest": evidence_digest,
            },
        )

    def create_candidate_from_patch_proposal(
        self,
        workspace_id: str,
        actor: str,
        code_workspace_id: str,
        proposal: dict[str, Any],
        *,
        notes: str = "",
    ) -> dict[str, Any]:
        """Record an H5.3 minimal-patch proposal as an untested candidate."""
        if not isinstance(proposal, dict):
            raise CodeWorkspaceError(
                "patch proposal must be an object", "invalid_patch_proposal"
            )
        base = proposal.get("base")
        changes = proposal.get("changes")
        if (
            not isinstance(base, dict)
            or not str(base.get("library_id") or "").strip()
            or not str(base.get("snapshot_id") or "").strip()
            or not isinstance(changes, list)
            or not changes
        ):
            raise CodeWorkspaceError(
                "patch proposal requires base library/snapshot and changes",
                "invalid_patch_proposal",
            )
        workspace = self.store.get_workspace(workspace_id, code_workspace_id)
        if workspace is None:
            raise CodeWorkspaceError("code workspace not found", "workspace_not_found")
        if workspace.get("status") != "open":
            raise CodeWorkspaceError("code workspace is not open", "workspace_closed")
        if str(base.get("snapshot_id") or "") != str(workspace.get("base_snapshot_id") or ""):
            raise CodeWorkspaceError(
                "patch proposal base snapshot does not match code workspace",
                "base_snapshot_mismatch",
            )
        patch = json.dumps(
            proposal,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        digest = "sha256:" + hashlib.sha256(patch.encode("utf-8")).hexdigest()
        derivation = CodeDerivation(
            workspace_id=workspace_id,
            derivation_id=str(proposal.get("derivation_id") or ("deriv_" + uuid.uuid4().hex[:16])),
            code_workspace_id=code_workspace_id,
            base_snapshot_id=str(workspace.get("base_snapshot_id") or ""),
            base_tool_release=str(workspace.get("base_tool_release") or ""),
            patch_hash=digest,
            patch_text=patch,
            test_status="not_run",
            tests=[],
            sbom=proposal.get("sbom") if isinstance(proposal.get("sbom"), dict) else {},
            notes=notes or str(proposal.get("notes") or ""),
            status="candidate",
            created_by=actor,
            code_digest=digest,
            environment_digest=environment_code_digest(base),
            evidence_digest=evidence_refs_digest(proposal.get("evidence_refs") or ()),
        )
        return self.store.save_derivation(derivation, actor) or derivation.to_dict()

    def list_derivations(self, workspace_id: str, code_workspace_id: str) -> list[dict[str, Any]]:
        return self.store.list_derivations(workspace_id, code_workspace_id)

    def get_derivation(self, workspace_id: str, derivation_id: str) -> dict[str, Any] | None:
        return self.store.get_derivation(workspace_id, derivation_id)

    def parameter_staleness(
        self,
        workspace_id: str,
        derivation_id: str,
        parameters: Any,
    ) -> dict[str, Any]:
        derivation = self.store.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeWorkspaceError("code derivation not found", "derivation_not_found")
        current = parameter_digests(parameters)
        stored = ParameterDigests(
            parameter_digest=str(derivation.get("parameter_digest") or ""),
            critical_parameter_digest=str(derivation.get("critical_parameter_digest") or ""),
            runtime_parameter_digest=str(derivation.get("runtime_parameter_digest") or ""),
        )
        return {
            "status": compare_parameter_digests(stored, current),
            "derivation_id": derivation_id,
            "stored": stored.to_dict(),
            "current": current.to_dict(),
        }

    def record_test_attestation(
        self,
        workspace_id: str,
        derivation_id: str,
        result: dict[str, Any],
        *,
        secret: str | None = None,
    ) -> dict[str, Any]:
        """Apply a signed sandbox result to a candidate derivation."""
        derivation = self.store.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeWorkspaceError("code derivation not found", "derivation_not_found")
        if derivation.get("status") != "candidate":
            raise CodeWorkspaceError("derivation is not a candidate", "derivation_not_candidate")
        configured = attestation_secret() if secret is None else str(secret)
        if not configured:
            raise CodeWorkspaceError(
                "sandbox attestation secret not configured",
                "attestation_secret_required",
            )
        if not verify_result(result, configured):
            raise CodeWorkspaceError("invalid sandbox attestation", "invalid_attestation")
        try:
            expected_digest = proposal_sha256_from_patch(str(derivation.get("patch") or ""))
        except (ValueError, TypeError) as exc:
            raise CodeWorkspaceError("derivation patch is not a proposal bundle", "invalid_patch_bundle") from exc
        actual_digest = str((result.get("provenance") or {}).get("proposal_sha256") or "")
        if not actual_digest or not hmac.compare_digest(expected_digest, actual_digest):
            raise CodeWorkspaceError("sandbox result does not match derivation", "proposal_digest_mismatch")
        sandbox_status = str(result.get("status") or "")
        if sandbox_status == "passed":
            test_status = "passed"
        elif sandbox_status in {"failed", "timeout", "rejected"}:
            test_status = "failed"
        else:
            raise CodeWorkspaceError(f"unsupported sandbox status: {sandbox_status}", "invalid_sandbox_status")
        tests = [{
            "kind": "sandbox",
            "status": sandbox_status,
            "exit_code": result.get("exit_code"),
            "duration_seconds": result.get("duration_seconds"),
            "test_module": str(result.get("test_module") or ""),
            "image": str(result.get("image") or ""),
            "provenance": result.get("provenance") or {},
            "attestation": result.get("attestation") or {},
            "canonical_json": canonical_result(result),
            "canonical_sha256": canonical_result_sha256(result),
        }]
        return self.store.update_derivation_test(
            workspace_id, derivation_id, test_status, tests, "sandbox"
        )

    def record_materialization_validation(
        self,
        workspace_id: str,
        derivation_id: str,
        result: dict[str, Any],
        *,
        patch_hash: str,
        secret: str | None = None,
    ) -> dict[str, Any]:
        """Apply an H5.5 signed sandbox validation to a candidate derivation."""
        derivation = self.store.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeWorkspaceError("code derivation not found", "derivation_not_found")
        if derivation.get("status") != "candidate":
            raise CodeWorkspaceError("derivation is not a candidate", "derivation_not_candidate")
        configured = attestation_secret() if secret is None else str(secret)
        if not configured:
            raise CodeWorkspaceError(
                "sandbox attestation secret not configured",
                "attestation_secret_required",
            )
        if not verify_materialization_result(
            result, patch_hash=patch_hash, secret=configured
        ):
            raise CodeWorkspaceError(
                "invalid materialization attestation", "invalid_attestation"
            )
        sandbox_status = str(result.get("status") or "")
        if sandbox_status == "passed":
            test_status = "passed"
        elif sandbox_status == "failed":
            test_status = "failed"
        else:
            raise CodeWorkspaceError(
                f"unsupported materialization status: {sandbox_status}",
                "invalid_sandbox_status",
            )
        tests = [{
            "kind": "materialization",
            "status": sandbox_status,
            "failure_code": str(result.get("failure_code") or ""),
            "patch_hash": patch_hash,
            "bundle_id": str(result.get("bundle_id") or ""),
            "bundle_hash": str(result.get("bundle_hash") or ""),
            "image": str(result.get("image") or ""),
            "image_id": str(result.get("image_id") or ""),
            "artifacts": result.get("artifacts") or [],
            "attestation": result.get("attestation") or {},
            "canonical_json": canonical_materialization_result(
                result, patch_hash=patch_hash
            ),
            "canonical_sha256": materialization_result_sha256(
                result, patch_hash=patch_hash
            ),
        }]
        return self.store.update_derivation_test(
            workspace_id, derivation_id, test_status, tests, "sandbox"
        )

    def freeze_derivation(
        self,
        workspace_id: str,
        actor: str,
        derivation_id: str,
    ) -> dict[str, Any]:
        """Freeze an attested candidate after human review."""
        derivation = self.store.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeWorkspaceError("code derivation not found", "derivation_not_found")
        if derivation.get("status") != "candidate":
            raise CodeWorkspaceError("derivation is not a candidate", "derivation_not_candidate")
        if derivation.get("test_status") != "passed":
            raise CodeWorkspaceError("derivation tests must pass before freeze", "tests_not_passed")
        if not derivation.get("tests"):
            raise CodeWorkspaceError("derivation has no test evidence", "test_evidence_required")
        unresolved = unresolved_critical_from_patch(str(derivation.get("patch") or ""))
        if unresolved:
            raise CodeWorkspaceError(
                "unresolved critical parameters: " + ", ".join(unresolved),
                "unresolved_critical_parameters",
            )
        row = self.store.update_derivation_status(
            workspace_id, derivation_id, "approved", actor
        )
        if not row:
            raise CodeWorkspaceError("derivation is not a candidate", "derivation_not_candidate")
        return row
