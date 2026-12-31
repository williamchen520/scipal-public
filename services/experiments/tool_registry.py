"""Versioned executable tool registry (P0-5).

The registry is metadata and contract only. It does not run a tool, start a
container, or store artifact bytes.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event

TOOL_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{1,80}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
STATUSES = {"draft", "active", "retired"}
RELEASE_STATUSES = {"legacy", "draft", "approved", "rejected", "retired"}


class ToolRegistryError(ValueError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    tool_id: str
    version: str
    name: str
    description: str
    engine_ref: str
    image_digest: str
    entrypoint: str = ""
    container_image: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    parameter_schema: dict[str, Any] = field(default_factory=dict)
    qc_contract: dict[str, Any] = field(default_factory=dict)
    resource_profile: dict[str, Any] = field(default_factory=dict)
    status: str = "active"
    release_status: str = "legacy"
    source_snapshot_id: str = ""
    derivation_id: str = ""
    license: str = ""
    sbom: dict[str, Any] = field(default_factory=dict)
    test_report: dict[str, Any] = field(default_factory=dict)
    build_report: dict[str, Any] = field(default_factory=dict)
    approved_by: str = ""
    approved_at: str = ""
    contract_id: str = ""
    contract_hash: str = ""
    parameter_digest: str = ""
    critical_parameter_digest: str = ""
    runtime_parameter_digest: str = ""
    code_digest: str = ""
    environment_digest: str = ""
    evidence_digest: str = ""
    gate_results: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not TOOL_ID_RE.match(self.tool_id or ""):
            raise ToolRegistryError(f"invalid tool_id: {self.tool_id!r}")
        if not SEMVER_RE.match(self.version or ""):
            raise ToolRegistryError(f"invalid semver: {self.version!r}")
        if not str(self.engine_ref or "").strip():
            raise ToolRegistryError("engine_ref is required")
        if not DIGEST_RE.match(self.image_digest or ""):
            raise ToolRegistryError("image_digest must be sha256:<64 hex>")
        if self.container_image and not self.container_image.rstrip().endswith("@" + self.image_digest):
            raise ToolRegistryError("container_image must end with @<image_digest>")
        if self.status not in STATUSES:
            raise ToolRegistryError(f"invalid status: {self.status!r}")
        if self.release_status not in RELEASE_STATUSES:
            raise ToolRegistryError(f"invalid release_status: {self.release_status!r}")
        for name in (
            "input_schema", "output_schema", "parameter_schema",
            "qc_contract", "resource_profile", "sbom", "test_report", "build_report",
        ):
            if not isinstance(getattr(self, name), dict):
                raise ToolRegistryError(f"{name} must be an object")

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_id": self.tool_id,
            "version": self.version,
            "name": self.name,
            "description": self.description,
            "engine_ref": self.engine_ref,
            "image_digest": self.image_digest,
            "entrypoint": self.entrypoint,
            "container_image": self.container_image,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "parameter_schema": self.parameter_schema,
            "qc_contract": self.qc_contract,
            "resource_profile": self.resource_profile,
            "status": self.status,
            "release_status": self.release_status,
            "source_snapshot_id": self.source_snapshot_id,
            "derivation_id": self.derivation_id,
            "license": self.license,
            "sbom": self.sbom,
            "test_report": self.test_report,
            "build_report": self.build_report,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "contract_id": self.contract_id,
            "contract_hash": self.contract_hash,
            "parameter_digest": self.parameter_digest,
            "critical_parameter_digest": self.critical_parameter_digest,
            "runtime_parameter_digest": self.runtime_parameter_digest,
            "code_digest": self.code_digest,
            "environment_digest": self.environment_digest,
            "evidence_digest": self.evidence_digest,
            "gate_results": self.gate_results,
        }


class ToolStore(Protocol):
    def save(self, workspace_id: str, spec: ToolSpec, *, actor: str = "") -> dict[str, Any]: ...
    def get(self, workspace_id: str, tool_id: str, version: str) -> dict[str, Any] | None: ...
    def list(self, workspace_id: str, status: str = "") -> list[dict[str, Any]]: ...


class PostgresToolStore:
    def _row(self, row) -> dict[str, Any]:
        value = dict(row)
        value["created_at"] = value["created_at"].isoformat() if value.get("created_at") else None
        value["updated_at"] = value["updated_at"].isoformat() if value.get("updated_at") else None
        value["approved_at"] = value["approved_at"].isoformat() if value.get("approved_at") else ""
        for source, target in (("sbom_json", "sbom"), ("test_report_json", "test_report"),
                               ("build_report_json", "build_report"),
                               ("gate_results_json", "gate_results")):
            if source in value and target not in value:
                value[target] = value.pop(source) or {}
        return value

    def save(self, workspace_id: str, spec: ToolSpec, *, actor: str = "") -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO experiment_tools "
                "(workspace_id, tool_id, version, name, description, engine_ref, image_digest, "
                "entrypoint, container_image, input_schema, output_schema, parameter_schema, qc_contract, "
                "resource_profile, status, release_status, source_snapshot_id, derivation_id, license, "
                "sbom_json, test_report_json, build_report_json, approved_by, approved_at, contract_id, contract_hash, "
                "parameter_digest, critical_parameter_digest, runtime_parameter_digest, "
                "code_digest, environment_digest, evidence_digest, "
                "gate_results_json, created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,"
                "%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s) "
                "ON CONFLICT (workspace_id, tool_id, version) DO UPDATE SET "
                "name=EXCLUDED.name, description=EXCLUDED.description, engine_ref=EXCLUDED.engine_ref, "
                "image_digest=EXCLUDED.image_digest, entrypoint=EXCLUDED.entrypoint, "
                "container_image=EXCLUDED.container_image, "
                "input_schema=EXCLUDED.input_schema, output_schema=EXCLUDED.output_schema, "
                "parameter_schema=EXCLUDED.parameter_schema, qc_contract=EXCLUDED.qc_contract, "
                "resource_profile=EXCLUDED.resource_profile, status=EXCLUDED.status, "
                "release_status=EXCLUDED.release_status, source_snapshot_id=EXCLUDED.source_snapshot_id, "
                "derivation_id=EXCLUDED.derivation_id, license=EXCLUDED.license, "
                "sbom_json=EXCLUDED.sbom_json, test_report_json=EXCLUDED.test_report_json, "
                "build_report_json=EXCLUDED.build_report_json, approved_by=EXCLUDED.approved_by, "
                "approved_at=EXCLUDED.approved_at, contract_id=EXCLUDED.contract_id, "
                "contract_hash=EXCLUDED.contract_hash, "
                "parameter_digest=EXCLUDED.parameter_digest, "
                "critical_parameter_digest=EXCLUDED.critical_parameter_digest, "
                "runtime_parameter_digest=EXCLUDED.runtime_parameter_digest, "
                "code_digest=EXCLUDED.code_digest, "
                "environment_digest=EXCLUDED.environment_digest, "
                "evidence_digest=EXCLUDED.evidence_digest, "
                "gate_results_json=EXCLUDED.gate_results_json, updated_at=now() "
                "WHERE experiment_tools.release_status <> 'approved' "
                "OR EXCLUDED.release_status = 'retired' "
                "RETURNING *",
                (
                    workspace_id, spec.tool_id, spec.version, spec.name, spec.description,
                    spec.engine_ref, spec.image_digest, spec.entrypoint, spec.container_image,
                    json.dumps(spec.input_schema, ensure_ascii=False),
                    json.dumps(spec.output_schema, ensure_ascii=False),
                    json.dumps(spec.parameter_schema, ensure_ascii=False),
                    json.dumps(spec.qc_contract, ensure_ascii=False),
                    json.dumps(spec.resource_profile, ensure_ascii=False),
                    spec.status, spec.release_status, spec.source_snapshot_id, spec.derivation_id,
                    spec.license, json.dumps(spec.sbom, ensure_ascii=False),
                    json.dumps(spec.test_report, ensure_ascii=False),
                    json.dumps(spec.build_report, ensure_ascii=False),
                    spec.approved_by, spec.approved_at or None, spec.contract_id, spec.contract_hash,
                    spec.parameter_digest, spec.critical_parameter_digest,
                    spec.runtime_parameter_digest,
                    spec.code_digest, spec.environment_digest, spec.evidence_digest,
                    json.dumps(spec.gate_results, ensure_ascii=False), actor,
                ),
            ).fetchone()
            if row is None:
                raise ToolRegistryError(
                    "approved tool release cannot be overwritten; create a new version"
                )
            if row:
                for gate in spec.gate_results:
                    append_audit(pg, new_event(
                        workspace_id=workspace_id,
                        aggregate_type="tool_release",
                        aggregate_id=f"{spec.tool_id}@{spec.version}",
                        action="tool.release.gate_evaluated",
                        result="succeeded",
                        actor_id=actor,
                        object_digest=spec.contract_hash or spec.image_digest,
                        code_digest=spec.image_digest,
                        parameter_digest=spec.parameter_digest,
                        gate_id="tool_release",
                        rule_id=str(gate.get("rule_id") or ""),
                        gate_status=str(gate.get("status") or ""),
                        metadata={
                            "message": str(gate.get("message") or ""),
                            "details": list(gate.get("details") or []),
                            "tool_id": spec.tool_id,
                            "version": spec.version,
                        },
                    ))
                action = {
                    "approved": "tool.release.approved",
                    "retired": "tool.release.retired",
                }.get(spec.release_status, "tool.release.draft_created")
                append_audit(pg, new_event(
                    workspace_id=workspace_id,
                    aggregate_type="tool_release",
                    aggregate_id=f"{spec.tool_id}@{spec.version}",
                    action=action,
                    result="succeeded",
                    actor_id=actor,
                    object_digest=spec.contract_hash or spec.image_digest,
                    code_digest=spec.image_digest,
                    environment_digest=spec.container_image,
                    parameter_digest=spec.parameter_digest,
                    metadata={
                        "tool_id": spec.tool_id,
                        "version": spec.version,
                        "release_status": spec.release_status,
                        "derivation_id": spec.derivation_id,
                        "contract_hash": spec.contract_hash,
                        "critical_parameter_digest": spec.critical_parameter_digest,
                        "runtime_parameter_digest": spec.runtime_parameter_digest,
                        "evidence_digest": spec.evidence_digest,
                    },
                ))
            pg.commit()
        return self._row(row)

    def get(self, workspace_id: str, tool_id: str, version: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM experiment_tools WHERE workspace_id=%s AND tool_id=%s AND version=%s",
                (workspace_id, tool_id, version),
            ).fetchone()
        return self._row(row) if row else None

    def list(self, workspace_id: str, status: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            if status:
                rows = pg.execute(
                    "SELECT * FROM experiment_tools WHERE workspace_id=%s AND status=%s "
                    "ORDER BY tool_id, version DESC",
                    (workspace_id, status),
                ).fetchall()
            else:
                rows = pg.execute(
                    "SELECT * FROM experiment_tools WHERE workspace_id=%s "
                    "ORDER BY tool_id, version DESC",
                    (workspace_id,),
                ).fetchall()
        return [self._row(row) for row in rows]


class ToolRegistry:
    def __init__(self, store: ToolStore | None = None) -> None:
        self.store = store or PostgresToolStore()

    def register(
        self,
        workspace_id: str,
        spec: ToolSpec,
        *,
        actor: str = "",
        allow_override_approved: bool = False,
    ) -> dict[str, Any]:
        if not str(workspace_id or "").strip():
            raise ToolRegistryError("workspace_id is required")
        existing = self.store.get(workspace_id, spec.tool_id, spec.version)
        if (
            existing
            and str(existing.get("release_status") or "") == "approved"
            and not allow_override_approved
        ):
            raise ToolRegistryError(
                "approved tool release cannot be overwritten; create a new version"
            )
        return self.store.save(workspace_id, spec, actor=actor)

    def get(self, workspace_id: str, tool_id: str, version: str) -> dict[str, Any] | None:
        return self.store.get(workspace_id, tool_id, version)

    def list(self, workspace_id: str, status: str = "") -> list[dict[str, Any]]:
        if status and status not in STATUSES:
            raise ToolRegistryError(f"invalid status: {status!r}")
        return self.store.list(workspace_id, status)
