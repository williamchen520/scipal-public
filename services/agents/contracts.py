"""Agent plugin contracts (C1a).

No registry, no intake, no execution adapter. These dataclasses define the
boundary between an Agent plugin and SciPal.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from services.evidence.ref import EvidenceRef

AGENT_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{1,80}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+([+-][0-9A-Za-z.-]+)?$")
KINDS = {"analysis", "search", "transform", "render"}
ADAPTERS = {"local", "nextflow", "tes", "python"}
SUBJECT_TYPES = {"run", "artifact", "claim"}
STANCES = {"supports", "opposes", "neutral"}
INTAKE_POLICIES = {"always", "on_conflict", "manual"}
FEEDBACK_POLICIES = {"none", "advisory", "bounded", "human_required"}
STATUSES = {"completed", "failed", "cancelled"}
DATA_CLASSES = {"raw", "public", "mixed"}
EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible", "unknown"}
IDEMPOTENCY_SUPPORT = {"none", "keyed", "provider", "unknown"}
CANCEL_SEMANTICS = {"unsupported", "best_effort", "supported", "unknown"}


class AgentContractError(ValueError):
    """Invalid AgentManifest or AgentResult."""


@dataclass(frozen=True)
class ParameterSpec:
    name: str
    type: str
    target_step: str
    default: Any = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    values: tuple[Any, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ParameterSpec":
        name = str(data.get("name") or "").strip()
        kind = str(data.get("type") or "").strip()
        target = str(data.get("target_step") or "").strip()
        if not name or not kind or not target:
            raise AgentContractError("parameter requires name/type/target_step")
        if kind not in {"number", "integer", "string", "boolean", "enum"}:
            raise AgentContractError(f"invalid parameter type: {kind}")
        min_v = data.get("min")
        max_v = data.get("max")
        if min_v is not None and max_v is not None and float(min_v) > float(max_v):
            raise AgentContractError(f"{name}: min > max")
        values = tuple(data.get("values") or ())
        if kind == "enum" and not values:
            raise AgentContractError(f"{name}: enum requires values")
        return cls(
            name=name,
            type=kind,
            target_step=target,
            default=data.get("default"),
            min=float(min_v) if min_v is not None else None,
            max=float(max_v) if max_v is not None else None,
            step=float(data["step"]) if data.get("step") is not None else None,
            values=values,
        )


@dataclass(frozen=True)
class ArbitrationPolicy:
    intake: str = "on_conflict"
    subject_type: str = "run"
    default_stance: str = "neutral"
    feedback: str = "bounded"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ArbitrationPolicy":
        data = data or {}
        intake = str(data.get("intake") or "on_conflict")
        subject = str(data.get("subject_type") or "run")
        stance = str(data.get("default_stance") or "neutral")
        feedback = str(data.get("feedback") or "bounded")
        if intake not in INTAKE_POLICIES:
            raise AgentContractError(f"invalid intake policy: {intake}")
        if subject not in SUBJECT_TYPES:
            raise AgentContractError(f"invalid subject_type: {subject}")
        if stance not in STANCES:
            raise AgentContractError(f"invalid default_stance: {stance}")
        if feedback not in FEEDBACK_POLICIES:
            raise AgentContractError(f"invalid feedback policy: {feedback}")
        return cls(intake, subject, stance, feedback)


@dataclass(frozen=True)
class Permissions:
    data_class: str = "public"
    network: bool = False
    cloud: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "Permissions":
        data = data or {}
        data_class = str(data.get("data_class") or "public")
        if data_class not in DATA_CLASSES:
            raise AgentContractError(f"invalid data_class: {data_class}")
        return cls(data_class, bool(data.get("network", False)), bool(data.get("cloud", False)))


@dataclass(frozen=True)
class AgentManifest:
    agent_id: str
    version: str
    kind: str
    engine_ref: str
    execution_adapter: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    state_schema: dict[str, Any]
    arbitration_policy: ArbitrationPolicy = field(default_factory=ArbitrationPolicy)
    adjustable_parameters: tuple[ParameterSpec, ...] = ()
    permissions: Permissions = field(default_factory=Permissions)
    description: str = ""
    effect_class: str = "unknown"
    idempotency_support: str = "none"
    idempotency_key_required: bool = False
    receipt_schema: dict[str, Any] = field(default_factory=dict)
    cancel_semantics: str = "unsupported"
    compensation_supported: bool = False
    external_operation_id_field: str = ""
    model_binding: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentManifest":
        agent_id = str(data.get("agent_id") or "").strip()
        version = str(data.get("version") or "").strip()
        kind = str(data.get("kind") or "").strip()
        engine_ref = str(data.get("engine_ref") or "").strip()
        adapter = str(data.get("execution_adapter") or "").strip()
        if not AGENT_ID_RE.match(agent_id):
            raise AgentContractError(f"invalid agent_id: {agent_id!r}")
        if not SEMVER_RE.match(version):
            raise AgentContractError(f"invalid version: {version!r}")
        if kind not in KINDS:
            raise AgentContractError(f"invalid kind: {kind!r}")
        if not engine_ref:
            raise AgentContractError("engine_ref is required")
        if adapter not in ADAPTERS:
            raise AgentContractError(f"invalid execution_adapter: {adapter!r}")
        for key in ("input_schema", "output_schema", "state_schema"):
            if not isinstance(data.get(key), dict):
                raise AgentContractError(f"{key} must be an object")
        params = tuple(ParameterSpec.from_dict(item) for item in (data.get("adjustable_parameters") or ()))
        effect_class = str(data.get("effect_class") or "unknown")
        idempotency_support = str(data.get("idempotency_support") or "none")
        cancel_semantics = str(data.get("cancel_semantics") or "unsupported")
        if effect_class not in EFFECT_CLASSES:
            raise AgentContractError(f"invalid effect_class: {effect_class!r}")
        if idempotency_support not in IDEMPOTENCY_SUPPORT:
            raise AgentContractError(f"invalid idempotency_support: {idempotency_support!r}")
        if cancel_semantics not in CANCEL_SEMANTICS:
            raise AgentContractError(f"invalid cancel_semantics: {cancel_semantics!r}")
        receipt_schema = data.get("receipt_schema") or {}
        if not isinstance(receipt_schema, dict):
            raise AgentContractError("receipt_schema must be an object")
        model_binding = data.get("model_binding") or {}
        if not isinstance(model_binding, dict):
            raise AgentContractError("model_binding must be an object")
        unknown_binding = set(model_binding) - {"provider", "model", "api_key_ref"}
        if unknown_binding:
            raise AgentContractError(f"unknown model_binding keys: {sorted(unknown_binding)}")
        for key, value in model_binding.items():
            if not isinstance(value, str):
                raise AgentContractError(f"model_binding.{key} must be a string")
        api_key_ref = str(model_binding.get("api_key_ref") or "")
        if api_key_ref and not re.match(r"^[A-Z][A-Z0-9_]*$", api_key_ref):
            raise AgentContractError("model_binding.api_key_ref must be an env var name")
        return cls(
            agent_id=agent_id,
            version=version,
            kind=kind,
            engine_ref=engine_ref,
            execution_adapter=adapter,
            input_schema=dict(data["input_schema"]),
            output_schema=dict(data["output_schema"]),
            state_schema=dict(data["state_schema"]),
            arbitration_policy=ArbitrationPolicy.from_dict(data.get("arbitration_policy")),
            adjustable_parameters=params,
            permissions=Permissions.from_dict(data.get("permissions")),
            description=str(data.get("description") or ""),
            effect_class=effect_class,
            idempotency_support=idempotency_support,
            idempotency_key_required=bool(data.get("idempotency_key_required", False)),
            receipt_schema=dict(receipt_schema),
            cancel_semantics=cancel_semantics,
            compensation_supported=bool(data.get("compensation_supported", False)),
            external_operation_id_field=str(data.get("external_operation_id_field") or ""),
            model_binding=dict(model_binding),
        )


@dataclass(frozen=True)
class SubjectRef:
    subject_type: str
    subject_id: str
    workspace_id: str = ""

    def __post_init__(self) -> None:
        if self.subject_type not in SUBJECT_TYPES:
            raise AgentContractError(f"invalid subject_type: {self.subject_type}")
        if not self.subject_id:
            raise AgentContractError("subject_id is required")


@dataclass(frozen=True)
class ArtifactRef:
    artifact_id: str
    sha256: str
    media_type: str = ""
    role: str = "output"

    def __post_init__(self) -> None:
        if not self.artifact_id or not self.sha256:
            raise AgentContractError("artifact_id and sha256 are required")


@dataclass(frozen=True)
class AgentResult:
    result_id: str
    run_id: str
    agent_id: str
    agent_version: str
    manifest_hash: str
    subject_ref: SubjectRef
    status: str
    actual: dict[str, Any] = field(default_factory=dict)
    evidence_refs: tuple[EvidenceRef, ...] = ()
    artifact_refs: tuple[ArtifactRef, ...] = ()
    metrics: dict[str, Any] = field(default_factory=dict)
    trace_ref: str = ""
    error: str = ""
    idempotency_key: str = ""
    started_at: str = ""
    finished_at: str = ""

    def __post_init__(self) -> None:
        if not self.result_id or not self.run_id:
            raise AgentContractError("result_id and run_id are required")
        if not AGENT_ID_RE.match(self.agent_id):
            raise AgentContractError(f"invalid agent_id: {self.agent_id!r}")
        if not SEMVER_RE.match(self.agent_version):
            raise AgentContractError(f"invalid agent_version: {self.agent_version!r}")
        if len(self.manifest_hash) != 64:
            raise AgentContractError("manifest_hash must be sha256 hex")
        if self.status not in STATUSES:
            raise AgentContractError(f"invalid status: {self.status}")
        if not isinstance(self.actual, dict):
            raise AgentContractError("actual must be an object")
        if self.status == "completed" and not self.evidence_refs and not self.artifact_refs:
            raise AgentContractError("completed result requires evidence_refs or artifact_refs")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentResult":
        subject = data.get("subject_ref")
        if not isinstance(subject, dict):
            raise AgentContractError("subject_ref must be an object")
        evidence = tuple(_evidence_ref(item) for item in (data.get("evidence_refs") or ()))
        artifacts = tuple(ArtifactRef(**item) for item in (data.get("artifact_refs") or ()))
        return cls(
            result_id=str(data.get("result_id") or ""),
            run_id=str(data.get("run_id") or ""),
            agent_id=str(data.get("agent_id") or ""),
            agent_version=str(data.get("agent_version") or ""),
            manifest_hash=str(data.get("manifest_hash") or ""),
            subject_ref=SubjectRef(
                subject_type=str(subject.get("subject_type") or ""),
                subject_id=str(subject.get("subject_id") or ""),
                workspace_id=str(subject.get("workspace_id") or ""),
            ),
            status=str(data.get("status") or ""),
            actual=dict(data.get("actual") or {}),
            evidence_refs=evidence,
            artifact_refs=artifacts,
            metrics=dict(data.get("metrics") or {}),
            trace_ref=str(data.get("trace_ref") or ""),
            error=str(data.get("error") or ""),
            idempotency_key=str(data.get("idempotency_key") or ""),
            started_at=str(data.get("started_at") or ""),
            finished_at=str(data.get("finished_at") or ""),
        )


def _evidence_ref(data: dict[str, Any]) -> EvidenceRef:
    kind = str(data.get("source_kind") or "")
    if kind not in {"literature", "code", "computed"}:
        raise AgentContractError(f"invalid evidence source_kind: {kind!r}")
    document_id = str(data.get("document_id") or "").strip()
    if not document_id:
        raise AgentContractError("evidence document_id is required")
    anchor = data.get("anchor")
    if not isinstance(anchor, dict):
        raise AgentContractError("evidence anchor must be an object")
    return EvidenceRef(
        source_kind=kind,
        document_id=document_id,
        node_id=str(data.get("node_id") or ""),
        quote=str(data.get("quote") or ""),
        anchor=dict(anchor),
        section_path=tuple(str(item) for item in (data.get("section_path") or [])),
        source_marker=dict(data.get("source_marker") or {}),
        relation=str(data.get("relation") or ""),
        strength=float(data["strength"]) if data.get("strength") is not None else None,
        tree_hash=str(data.get("tree_hash") or ""),
    )
