"""B7: ToolRelease promotion from CodeDerivation to approved production tool."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from services.experiments.tool_registry import ToolRegistry, ToolSpec
from services.governance.approvals import ApprovalError, ApprovalRegistry
from services.governance.gates import code_release_gate_results, summarize_gate
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.tool_contracts import ToolContractRegistry


class ToolReleaseError(ValueError):
    def __init__(self, message: str, code: str = "tool_release_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tool_release_digest(row: dict[str, Any]) -> str:
    """Stable digest of the executable release content used for approval.

    Approval must bind everything that can change what a runner executes, not
    just the identity fields.  Status/promotion fields are intentionally
    excluded so a ticket remains valid across the draft -> approved transition.
    """
    spec = _spec_from_row(row)
    payload = {
        key: value
        for key, value in spec.to_dict().items()
        if key not in {
            "status", "release_status", "approved_by", "approved_at", "gate_results",
        }
    }
    raw = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str,
    )
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def require_runnable_tool(tool: dict[str, Any]) -> None:
    status = str(tool.get("release_status") or "legacy")
    if status == "approved":
        return
    if status == "legacy":
        raise ToolReleaseError(
            "legacy tool release must be explicitly approved before running",
            "legacy_tool_requires_approval",
        )
    raise ToolReleaseError(f"tool release is not approved: {status}", "tool_release_not_approved")


RELEASE_DIGEST_FIELDS = (
    "code_digest",
    "environment_digest",
    "evidence_digest",
    "parameter_digest",
    "critical_parameter_digest",
    "runtime_parameter_digest",
)


def require_current_release_digests(
    tool: dict[str, Any],
    derivation: dict[str, Any] | None,
) -> None:
    """Block a release/run when code/environment/evidence/parameter digests drifted."""
    if not derivation:
        return
    for field in RELEASE_DIGEST_FIELDS:
        tool_value = str(tool.get(field) or "")
        derivation_value = str(derivation.get(field) or "")
        if tool_value and derivation_value and tool_value != derivation_value:
            code = {
                "code_digest": "code_stale",
                "environment_digest": "environment_stale",
                "evidence_digest": "evidence_stale",
            }.get(field, "parameter_stale")
            raise ToolReleaseError(
                f"release digest mismatch: {field}",
                code,
            )


def require_current_parameter_digests(
    tool: dict[str, Any],
    derivation: dict[str, Any] | None,
) -> None:
    require_current_release_digests(tool, derivation)


def _spec_from_row(row: dict[str, Any]) -> ToolSpec:
    return ToolSpec(
        tool_id=str(row.get("tool_id") or ""),
        version=str(row.get("version") or ""),
        name=str(row.get("name") or ""),
        description=str(row.get("description") or ""),
        engine_ref=str(row.get("engine_ref") or ""),
        image_digest=str(row.get("image_digest") or ""),
        entrypoint=str(row.get("entrypoint") or ""),
        container_image=str(row.get("container_image") or ""),
        input_schema=row.get("input_schema") or {},
        output_schema=row.get("output_schema") or {},
        parameter_schema=row.get("parameter_schema") or {},
        qc_contract=row.get("qc_contract") or {},
        resource_profile=row.get("resource_profile") or {},
        status=str(row.get("status") or "draft"),
        release_status=str(row.get("release_status") or "legacy"),
        source_snapshot_id=str(row.get("source_snapshot_id") or ""),
        derivation_id=str(row.get("derivation_id") or ""),
        license=str(row.get("license") or ""),
        sbom=row.get("sbom") or row.get("sbom_json") or {},
        test_report=row.get("test_report") or row.get("test_report_json") or {},
        build_report=row.get("build_report") or row.get("build_report_json") or {},
        approved_by=str(row.get("approved_by") or ""),
        approved_at=str(row.get("approved_at") or ""),
        contract_id=str(row.get("contract_id") or ""),
        contract_hash=str(row.get("contract_hash") or ""),
        parameter_digest=str(row.get("parameter_digest") or ""),
        critical_parameter_digest=str(row.get("critical_parameter_digest") or ""),
        runtime_parameter_digest=str(row.get("runtime_parameter_digest") or ""),
        code_digest=str(row.get("code_digest") or ""),
        environment_digest=str(row.get("environment_digest") or ""),
        evidence_digest=str(row.get("evidence_digest") or ""),
        gate_results=list(row.get("gate_results") or row.get("gate_results_json") or []),
    )


class ToolReleaseRegistry:
    def __init__(self, tools: ToolRegistry | None = None, derivations: CodeWorkspaceRegistry | None = None,
                 contracts: ToolContractRegistry | None = None,
                 approvals: ApprovalRegistry | None = None) -> None:
        self.tools = tools or ToolRegistry()
        self.derivations = derivations or CodeWorkspaceRegistry()
        self.contracts = contracts or ToolContractRegistry()
        self.approvals = approvals or ApprovalRegistry()

    def _require_approval(
        self,
        *,
        approval_id: str,
        workspace_id: str,
        action: str,
        tool_id: str,
        version: str,
        row: dict[str, Any],
        actor: str,
        scope: str = "",
    ) -> None:
        if not approval_id:
            raise ToolReleaseError("approval_id is required", "approval_required")
        try:
            self.approvals.use(
                approval_id,
                workspace_id=workspace_id,
                action=action,
                target_type="tool_release",
                target_id=f"{tool_id}@{version}",
                target_digest=tool_release_digest(row),
                scope=scope,
                actor=actor,
            )
        except ApprovalError as exc:
            raise ToolReleaseError(str(exc), exc.code) from exc

    def _require_freeze_approval(
        self,
        *,
        approval_id: str,
        workspace_id: str,
        derivation_id: str,
        target_digest: str,
        actor: str,
        scope: str = "",
    ) -> None:
        if not approval_id:
            raise ToolReleaseError("approval_id is required", "approval_required")
        if not target_digest:
            raise ToolReleaseError("derivation patch_hash is required", "approval_target_required")
        try:
            self.approvals.use(
                approval_id,
                workspace_id=workspace_id,
                action="code.derivation.freeze",
                target_type="code_derivation",
                target_id=derivation_id,
                target_digest=target_digest,
                scope=scope,
                actor=actor,
            )
        except ApprovalError as exc:
            raise ToolReleaseError(str(exc), exc.code) from exc

    def _release_gate_results(self, workspace_id: str, row: dict[str, Any]) -> list[Any]:
        derivation = None
        derivation_id = str(row.get("derivation_id") or "")
        if derivation_id:
            derivation = self.derivations.get_derivation(workspace_id, derivation_id)
        test_report = row.get("test_report") or row.get("test_report_json") or {}
        contract_in_use = bool(row.get("contract_id") or row.get("contract_hash"))
        return code_release_gate_results(
            derivation_status=str((derivation or {}).get("status") or "unknown"),
            test_status=str(test_report.get("status") or ""),
            tests_present=bool(test_report.get("tests") or row.get("tests")),
            sbom_present=bool(row.get("sbom") or row.get("sbom_json")),
            license_present=bool(row.get("license")),
            contract_bound=(
                bool(row.get("contract_id") and row.get("contract_hash"))
                if contract_in_use else None
            ),
        )

    def _release_gates(self, workspace_id: str, row: dict[str, Any]) -> dict[str, Any]:
        return summarize_gate(self._release_gate_results(workspace_id, row))

    def _require_bound_contract(self, workspace_id: str, contract_id: str, contract_hash: str) -> None:
        if not contract_id and not contract_hash:
            return
        if not contract_id or not contract_hash:
            raise ToolReleaseError("contract_id and contract_hash must be bound together", "contract_binding_incomplete")
        contract = self.contracts.get(workspace_id, contract_id)
        if contract is None:
            raise ToolReleaseError("tool contract not found", "contract_not_found")
        if contract.get("status") != "approved":
            raise ToolReleaseError("tool contract is not approved", "contract_not_approved")
        if str(contract.get("contract_hash") or "") != contract_hash:
            raise ToolReleaseError("tool contract_hash mismatch", "contract_hash_mismatch")

    def create_from_derivation(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        derivation_id = str(payload.get("derivation_id") or "").strip()
        if not derivation_id:
            raise ToolReleaseError("derivation_id is required", "invalid_request")
        derivation = self.derivations.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise ToolReleaseError("code derivation not found", "derivation_not_found")
        if derivation.get("status") != "candidate":
            raise ToolReleaseError("derivation is not a candidate", "derivation_not_candidate")
        if derivation.get("test_status") != "passed":
            raise ToolReleaseError("derivation tests must pass before release", "tests_not_passed")
        if not derivation.get("tests"):
            raise ToolReleaseError("derivation has no test evidence", "test_evidence_required")
        sbom = payload.get("sbom") or derivation.get("sbom") or {}
        if not isinstance(sbom, dict) or not sbom:
            raise ToolReleaseError("SBOM is required for release", "sbom_required")
        license_id = str(payload.get("license") or derivation.get("license") or "").strip()
        if not license_id:
            raise ToolReleaseError("license is required for release", "license_required")
        self._require_bound_contract(
            workspace_id, str(payload.get("contract_id") or ""), str(payload.get("contract_hash") or ""),
        )
        tool_id = str(payload.get("tool_id") or "").strip()
        version = str(payload.get("version") or "").strip()
        if not tool_id or not version:
            raise ToolReleaseError("tool_id and version are required", "invalid_request")
        self._require_freeze_approval(
            approval_id=str(payload.get("approval_id") or ""),
            workspace_id=workspace_id,
            derivation_id=derivation_id,
            target_digest=str(derivation.get("patch_hash") or ""),
            actor=actor,
            scope=str(payload.get("approval_scope") or ""),
        )
        spec = ToolSpec(
            tool_id=tool_id,
            version=version,
            name=str(payload.get("name") or f"{tool_id}@{version}"),
            description=str(payload.get("description") or ""),
            engine_ref=str(payload.get("engine_ref") or ""),
            image_digest=str(payload.get("image_digest") or ""),
            entrypoint=str(payload.get("entrypoint") or ""),
            container_image=str(payload.get("container_image") or ""),
            input_schema=payload.get("input_schema") or {},
            output_schema=payload.get("output_schema") or {},
            parameter_schema=payload.get("parameter_schema") or {},
            qc_contract=payload.get("qc_contract") or {},
            resource_profile=payload.get("resource_profile") or {},
            status="draft",
            release_status="draft",
            source_snapshot_id=str(derivation.get("base_snapshot_id") or ""),
            derivation_id=derivation_id,
            license=license_id,
            sbom=sbom,
            test_report=payload.get("test_report") or {"status": derivation.get("test_status"), "tests": derivation.get("tests") or []},
            build_report=payload.get("build_report") or {},
            contract_id=str(payload.get("contract_id") or ""),
            contract_hash=str(payload.get("contract_hash") or ""),
            parameter_digest=str(derivation.get("parameter_digest") or ""),
            critical_parameter_digest=str(derivation.get("critical_parameter_digest") or ""),
            runtime_parameter_digest=str(derivation.get("runtime_parameter_digest") or ""),
            code_digest=str(derivation.get("code_digest") or ""),
            environment_digest=str(derivation.get("environment_digest") or ""),
            evidence_digest=str(derivation.get("evidence_digest") or ""),
        )
        row = self.tools.register(workspace_id, spec, actor=actor)
        self.derivations.freeze_derivation(workspace_id, actor, derivation_id)
        return row

    def approve(
        self, workspace_id: str, actor: str, tool_id: str, version: str,
        *, approval_id: str = "", approval_scope: str = "",
    ) -> dict[str, Any]:
        row = self.tools.get(workspace_id, tool_id, version)
        if row is None:
            raise ToolReleaseError("tool release not found", "tool_release_not_found")
        if str(row.get("release_status") or "") != "draft":
            raise ToolReleaseError("only draft tool releases can be approved", "not_draft")
        if not row.get("license"):
            raise ToolReleaseError("license is required", "license_required")
        if not (row.get("sbom") or row.get("sbom_json")):
            raise ToolReleaseError("SBOM is required", "sbom_required")
        self._require_bound_contract(
            workspace_id, str(row.get("contract_id") or ""), str(row.get("contract_hash") or ""),
        )
        self._require_approval(
            approval_id=approval_id,
            workspace_id=workspace_id,
            action="tool.release.approve",
            tool_id=tool_id,
            version=version,
            row=row,
            actor=actor,
            scope=approval_scope,
        )
        gate_results = self._release_gate_results(workspace_id, row)
        gate_summary = summarize_gate(gate_results)
        if not gate_summary["ok"]:
            raise ToolReleaseError("release gates blocked", "release_gate_blocked")
        spec = _spec_from_row(row)
        approved = ToolSpec(
            **{**spec.__dict__, "status": "active", "release_status": "approved",
               "approved_by": actor, "approved_at": _now(),
               "gate_results": [item.to_dict() for item in gate_results]}
        )
        return self.tools.register(workspace_id, approved, actor=actor)

    def adopt_legacy(
        self, workspace_id: str, actor: str, tool_id: str, version: str,
        *, approval_id: str = "", approval_scope: str = "",
    ) -> dict[str, Any]:
        """Explicitly promote a pre-release-system (legacy) tool with a human ticket.

        Legacy rows predate derivation/SBOM evidence, so this path does not reuse
        the draft release gates; it still requires a single-use approval bound to
        the exact release digest.
        """
        row = self.tools.get(workspace_id, tool_id, version)
        if row is None:
            raise ToolReleaseError("tool release not found", "tool_release_not_found")
        if str(row.get("release_status") or "") != "legacy":
            raise ToolReleaseError("only legacy tool releases can be adopted", "not_legacy")
        self._require_approval(
            approval_id=approval_id,
            workspace_id=workspace_id,
            action="tool.release.adopt_legacy",
            tool_id=tool_id,
            version=version,
            row=row,
            actor=actor,
            scope=approval_scope,
        )
        spec = _spec_from_row(row)
        adopted = ToolSpec(**{
            **spec.__dict__,
            "status": "active",
            "release_status": "approved",
            "approved_by": actor,
            "approved_at": _now(),
        })
        return self.tools.register(workspace_id, adopted, actor=actor)

    def retire(
        self, workspace_id: str, actor: str, tool_id: str, version: str,
        *, approval_id: str = "", approval_scope: str = "",
    ) -> dict[str, Any]:
        row = self.tools.get(workspace_id, tool_id, version)
        if row is None:
            raise ToolReleaseError("tool release not found", "tool_release_not_found")
        if str(row.get("release_status") or "") == "retired":
            return row
        if str(row.get("release_status") or "") not in {"approved", "draft"}:
            raise ToolReleaseError("only approved/draft release can be retired", "not_retirable")
        self._require_approval(
            approval_id=approval_id,
            workspace_id=workspace_id,
            action="tool.release.retire",
            tool_id=tool_id,
            version=version,
            row=row,
            actor=actor,
            scope=approval_scope,
        )
        spec = _spec_from_row(row)
        retired = ToolSpec(**{**spec.__dict__, "status": "retired", "release_status": "retired"})
        return self.tools.register(
            workspace_id, retired, actor=actor, allow_override_approved=True,
        )

    def get(self, workspace_id: str, tool_id: str, version: str) -> dict[str, Any] | None:
        return self.tools.get(workspace_id, tool_id, version)

    def list(self, workspace_id: str, status: str = "") -> list[dict[str, Any]]:
        return self.tools.list(workspace_id, status)
