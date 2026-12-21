"""BioAgent code-authoring capability contracts and local provider.

This is the SciPal-owned boundary for code understanding/authoring. The local
provider uses CodeRAG evidence plus an injected completion callable; it never
applies or executes generated code. DSH is an optional provider, not a
dependency of this module.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Protocol, Sequence

from code_rag.answer import evidence
from code_rag.implement import build_prompt, build_proposal, parse_response
from services.agents.bio_context_handoff import provider_handoff
from services.runtime.bio_context import ContextPackError
from services.runtime.code_parameters import (
    environment_code_digest,
    evidence_refs_digest,
    extract_from_files,
    extract_inferred_parameters,
    files_code_digest,
    parameter_digests,
)

ROLES = {"executor", "planner", "author", "reviewer"}
DATA_ACCESS = {"metadata_only", "schema_only", "approved_data"}
ARTIFACT_STATUSES = {"proposed", "candidate", "reviewed", "frozen", "released", "rejected"}
DEFAULT_CODE_AUTHORING_PROVIDER = "local_model"


class CodeAuthoringError(ValueError):
    def __init__(self, message: str, code: str = "code_authoring_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class BioCodeCapability:
    role: str = "author"
    can_analyze_source: bool = True
    can_author_code: bool = True
    can_patch_code: bool = False
    languages: tuple[str, ...] = ("python",)
    package_managers: tuple[str, ...] = ()
    workflow_dsls: tuple[str, ...] = ()
    providers: tuple[str, ...] = ("local_model",)
    can_check_architecture: bool = False
    diagnostic_providers: tuple[str, ...] = ()
    sandbox_required: bool = True
    network_default: bool = False
    tests_required: bool = True
    review_required: bool = True
    data_access: str = "metadata_only"

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise CodeAuthoringError(f"invalid code role: {self.role!r}")
        if self.data_access not in DATA_ACCESS:
            raise CodeAuthoringError(f"invalid data_access: {self.data_access!r}")
        if (self.can_author_code or self.can_patch_code):
            if not self.sandbox_required:
                raise CodeAuthoringError("code authoring requires sandbox_required")
            if not self.tests_required:
                raise CodeAuthoringError("code authoring requires tests_required")
            if not self.review_required:
                raise CodeAuthoringError("code authoring requires review_required")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BioCodeCapability":
        return cls(**{
            "role": str(data.get("role") or "author"),
            "can_analyze_source": bool(data.get("can_analyze_source", True)),
            "can_author_code": bool(data.get("can_author_code", True)),
            "can_patch_code": bool(data.get("can_patch_code", False)),
            "languages": tuple(str(item) for item in (data.get("languages") or ("python",))),
            "package_managers": tuple(str(item) for item in (data.get("package_managers") or ())),
            "workflow_dsls": tuple(str(item) for item in (data.get("workflow_dsls") or ())),
            "providers": tuple(str(item) for item in (data.get("providers") or ("local_model",))),
            "can_check_architecture": bool(data.get("can_check_architecture", False)),
            "diagnostic_providers": tuple(
                str(item) for item in (data.get("diagnostic_providers") or ())
            ),
            "sandbox_required": bool(data.get("sandbox_required", True)),
            "network_default": bool(data.get("network_default", False)),
            "tests_required": bool(data.get("tests_required", True)),
            "review_required": bool(data.get("review_required", True)),
            "data_access": str(data.get("data_access") or "metadata_only"),
        })

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "can_analyze_source": self.can_analyze_source,
            "can_author_code": self.can_author_code,
            "can_patch_code": self.can_patch_code,
            "languages": list(self.languages),
            "package_managers": list(self.package_managers),
            "workflow_dsls": list(self.workflow_dsls),
            "providers": list(self.providers),
            "can_check_architecture": self.can_check_architecture,
            "diagnostic_providers": list(self.diagnostic_providers),
            "sandbox_required": self.sandbox_required,
            "network_default": self.network_default,
            "tests_required": self.tests_required,
            "review_required": self.review_required,
            "data_access": self.data_access,
        }


@dataclass(frozen=True)
class CodeAnalysisRequest:
    target: str
    question: str = ""
    top_k: int = 5


@dataclass(frozen=True)
class CodeAuthoringRequest:
    task: str
    target_paths: tuple[str, ...] = ()
    base_snapshot: str = ""
    top_k: int = 5
    allowed_languages: tuple[str, ...] = ()
    context_pack: dict[str, Any] | None = None


@dataclass(frozen=True)
class CodeRepairRequest:
    task: str
    logs: str
    files: tuple[dict[str, str], ...] = ()
    target_paths: tuple[str, ...] = ()
    base_snapshot: str = ""
    top_k: int = 5
    context_pack: dict[str, Any] | None = None


@dataclass(frozen=True)
class CodeAnalysis:
    target: str
    package_version: str = ""
    entrypoint: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()
    licenses: tuple[str, ...] = ()
    sbom: dict[str, Any] = field(default_factory=dict)
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    failure_modes: tuple[str, ...] = ()
    evidence_refs: tuple[dict[str, Any], ...] = ()
    provider: str = ""
    model: str = ""
    notes: str = ""
    architecture_diagnostics: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.target.strip():
            raise CodeAuthoringError("analysis target is required")


@dataclass(frozen=True)
class CodeProposal:
    proposal_id: str
    task: str
    base_snapshot: str
    summary: str
    files: tuple[dict[str, str], ...]
    citations: tuple[str, ...] = ()
    environment: dict[str, Any] = field(default_factory=dict)
    evidence_refs: tuple[dict[str, Any], ...] = ()
    tests: tuple[str, ...] = ()
    expected_outputs: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    parameters: tuple[dict[str, Any], ...] = ()
    critical_parameters: tuple[str, ...] = ()
    hidden_critical: tuple[str, ...] = ()
    parameter_digest: str = ""
    critical_parameter_digest: str = ""
    runtime_parameter_digest: str = ""
    code_digest: str = ""
    environment_digest: str = ""
    evidence_digest: str = ""
    provider: str = ""
    model: str = ""
    status: str = "proposed"
    note: str = "proposal only; not written, not applied, not executed"
    architecture_diagnostics: dict[str, Any] = field(default_factory=dict)
    proposal_gate: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.proposal_id or not self.task:
            raise CodeAuthoringError("proposal_id and task are required")
        if not self.files:
            raise CodeAuthoringError("proposal requires files")
        if self.status != "proposed":
            raise CodeAuthoringError("code proposal must start as proposed")


@dataclass(frozen=True)
class CodeArtifact:
    proposal_id: str
    code_digest: str
    patch_hash: str = ""
    environment_digest: str = ""
    test_results: dict[str, Any] = field(default_factory=dict)
    sbom: dict[str, Any] = field(default_factory=dict)
    licenses: tuple[str, ...] = ()
    review_ref: str = ""
    approval_ref: str = ""
    status: str = "candidate"
    base_snapshot: str = ""
    base_tool_contract: str = ""
    base_tool_release: str = ""

    def __post_init__(self) -> None:
        if self.status not in ARTIFACT_STATUSES:
            raise CodeAuthoringError(f"invalid artifact status: {self.status!r}")
        if not self.proposal_id or not self.code_digest:
            raise CodeAuthoringError("proposal_id and code_digest are required")
        if self.status in {"reviewed", "frozen", "released"}:
            if not self.review_ref:
                raise CodeAuthoringError("review ref is required for reviewed/frozen/released code")
            if not self.approval_ref:
                raise CodeAuthoringError("approval ref is required for reviewed/frozen/released code")


class CodeAuthoringProvider(Protocol):
    """Provider boundary: SciPal owns verification, approval and promotion."""

    def analyze(self, request: CodeAnalysisRequest) -> CodeAnalysis: ...
    def propose(self, request: CodeAuthoringRequest) -> CodeProposal: ...
    def propose_tests(self, request: CodeAuthoringRequest) -> CodeProposal: ...
    def repair(self, request: CodeRepairRequest) -> CodeProposal: ...


class LocalCodeAuthoringProvider:
    """CodeRAG-backed local provider; no DSH dependency.

    `search(query, top_k)` supplies CodeRAG hits and `complete(system, user)`
    supplies a model completion. The provider only returns proposals; callers
    must still run sandbox/tests/review before promotion.
    """

    def __init__(
        self,
        search: Callable[[str, int], Iterable[dict[str, Any]]],
        complete: Callable[[str, str], str],
        *,
        provider: str = "local_model",
        model: str = "",
        architecture_diagnostics: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        self.search = search
        self.complete = complete
        self.provider = provider
        self.model = model
        self.architecture_diagnostics = architecture_diagnostics

    def _diagnostics(self) -> dict[str, Any]:
        if not callable(self.architecture_diagnostics):
            return {}
        try:
            return dict(self.architecture_diagnostics() or {})
        except Exception:  # noqa: BLE001 - diagnostics must not break authoring
            return {"available": False, "reason": "diagnostics_failed"}

    def _items(self, query: str, top_k: int) -> list[dict[str, Any]]:
        hits = list(self.search(query, max(1, int(top_k))))
        items = evidence(hits, limit=max(1, min(int(top_k), 10)))
        if not items:
            raise CodeAuthoringError("evidence insufficient", "evidence_insufficient")
        return items

    def analyze(self, request: CodeAnalysisRequest) -> CodeAnalysis:
        items = self._items(
            f"{request.target} {request.question}".strip(), request.top_k
        )
        first = items[0]
        refs = tuple({
            "id": item["id"],
            "unit_id": item.get("unit_id", ""),
            "symbol_name": item.get("symbol_name", ""),
            "path": item.get("path", ""),
            "start_line": item.get("start_line", 0),
            "end_line": item.get("end_line", 0),
            "ref": item.get("ref", ""),
            "package_version": item.get("package_version", ""),
        } for item in items)
        return CodeAnalysis(
            target=request.target,
            package_version=str(first.get("package_version") or ""),
            evidence_refs=refs,
            provider=self.provider,
            model=self.model,
            notes=request.question,
            architecture_diagnostics=self._diagnostics(),
        )

    def propose(self, request: CodeAuthoringRequest) -> CodeProposal:
        target_paths = [str(path) for path in request.target_paths if str(path).strip()]
        items = self._items(request.task, request.top_k)
        system, user = build_prompt(request.task, target_paths, items)
        if request.context_pack is not None:
            try:
                handoff = provider_handoff(
                    request.context_pack, provider=self.provider,
                )
            except ContextPackError as exc:
                raise CodeAuthoringError(str(exc), "invalid_context_pack") from exc
            user += (
                "\n\nBioContextPack (bounded provider view; use SciPal tools for "
                "more evidence):\n"
                + json.dumps(handoff, ensure_ascii=False, sort_keys=True)
            )
        parsed = parse_response(self.complete(system, user))
        raw = build_proposal(
            task=request.task,
            data=parsed,
            items=items,
            target_paths=target_paths or None,
        )
        files = tuple(dict(item) for item in raw.get("files") or ())
        environment = dict(raw.get("environment") or {})
        evidence_refs = tuple({
            "id": str(item.get("id") or item.get("unit_id") or item.get("ref") or ""),
            "path": str(item.get("path") or ""),
            "ref": str(item.get("ref") or ""),
            "package_version": str(item.get("package_version") or ""),
        } for item in items if isinstance(item, dict))
        extraction = extract_from_files(files)
        llm_extraction = extract_inferred_parameters(
            raw.get("parameter_facts") or (), source="llm",
        )
        deterministic_names = {item.name for item in extraction.parameters}
        merged = [
            *extraction.parameters,
            *(
                item for item in llm_extraction.parameters
                if item.name not in deterministic_names
            ),
        ]
        digests = parameter_digests(item.to_dict() for item in merged)
        return CodeProposal(
            proposal_id=str(raw["proposal_id"]),
            task=request.task,
            base_snapshot=request.base_snapshot,
            summary=str(raw.get("summary") or ""),
            files=files,
            citations=tuple(str(item) for item in raw.get("citations") or ()),
            environment=environment,
            evidence_refs=evidence_refs,
            parameters=tuple(item.to_dict() for item in merged),
            critical_parameters=tuple(
                item.name for item in merged if item.critical
            ),
            hidden_critical=tuple(
                item.name for item in merged
                if item.hidden and item.critical
            ),
            parameter_digest=digests.parameter_digest,
            critical_parameter_digest=digests.critical_parameter_digest,
            runtime_parameter_digest=digests.runtime_parameter_digest,
            code_digest=files_code_digest(files),
            environment_digest=environment_code_digest(environment),
            evidence_digest=evidence_refs_digest(evidence_refs),
            provider=self.provider,
            model=self.model,
            status=str(raw.get("status") or "proposed"),
            note=str(raw.get("note") or ""),
            architecture_diagnostics=self._diagnostics(),
        )

    def repair(self, request: CodeRepairRequest) -> CodeProposal:
        task = request.task
        if request.logs.strip():
            task = f"{task}\n\nFailure logs:\n{request.logs.strip()}"
        repair_request = CodeAuthoringRequest(
            task=task,
            target_paths=request.target_paths or tuple(
                str(item.get("path") or "") for item in request.files
                if str(item.get("path") or "")
            ),
            base_snapshot=request.base_snapshot,
            top_k=request.top_k,
            context_pack=request.context_pack,
        )
        return self.propose(repair_request)

    def propose_tests(self, request: CodeAuthoringRequest) -> CodeProposal:
        """Return a test-only proposal; production files still need author review."""
        test_request = CodeAuthoringRequest(
            task=(
                f"{request.task}\n\n"
                "Write tests only. Do not modify production code."
            ),
            target_paths=request.target_paths,
            base_snapshot=request.base_snapshot,
            top_k=request.top_k,
            allowed_languages=request.allowed_languages,
            context_pack=request.context_pack,
        )
        proposal = self.propose(test_request)
        if not any(_is_test_path(str(item.get("path") or "")) for item in proposal.files):
            raise CodeAuthoringError(
                "test proposal must contain at least one test file",
                "test_file_required",
            )
        return proposal


def _is_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/").lower().lstrip("/")
    name = normalized.rsplit("/", 1)[-1]
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or "/tests/" in f"/{normalized}"
    )


def build_code_authoring_provider(
    search: Callable[[str, int], Iterable[dict[str, Any]]],
    complete: Callable[[str, str], str] | None = None,
    *,
    provider: str | None = None,
    model: str = "",
    dsh_command: Sequence[str] | None = None,
    dsh_cwd: str | None = None,
    dsh_permission_handler: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ts_agent_command: Sequence[str] | None = None,
    ts_agent_cwd: str | None = None,
    architecture_diagnostics: Callable[[], dict[str, Any]] | None = None,
) -> CodeAuthoringProvider:
    """Build the BioAgent code provider; local SciPal is the default.

    DSH is an explicit opt-in provider, not the default and not a runtime
    dependency. The local path uses SciPal CodeRAG/search plus an injected
    SciPal model completion callable.
    """
    name = (
        provider
        or os.environ.get("SCIPAL_BIO_CODE_PROVIDER", "")
        or DEFAULT_CODE_AUTHORING_PROVIDER
    ).strip().lower()
    if name in {"local", "local_model", "scipal"}:
        if complete is None:
            raise CodeAuthoringError(
                "local code provider requires a completion callable",
                "local_completion_required",
            )
        return LocalCodeAuthoringProvider(
            search, complete, provider="local_model", model=model,
            architecture_diagnostics=architecture_diagnostics,
        )
    if name in {"dsh", "dsh_acp"}:
        if architecture_diagnostics is not None:
            raise CodeAuthoringError(
                "architecture diagnostics require the local provider",
                "diagnostics_provider_unsupported",
            )
        from services.agents.dsh_acp import DshAcpCodeAuthoringProvider

        return DshAcpCodeAuthoringProvider(
            search,
            command=dsh_command,
            cwd=dsh_cwd,
            provider="dsh",
            model=model,
            permission_handler=dsh_permission_handler,
        )
    if name in {"ts_agent", "tsagent", "pi_agent", "pi"}:
        if architecture_diagnostics is not None:
            raise CodeAuthoringError(
                "architecture diagnostics require the local provider",
                "diagnostics_provider_unsupported",
            )
        from services.agents.ts_agent import TsAgentCodeAuthoringProvider

        return TsAgentCodeAuthoringProvider(
            search,
            command=ts_agent_command,
            cwd=ts_agent_cwd,
            provider="ts_agent",
            model=model,
        )
    raise CodeAuthoringError(
        f"unknown code authoring provider: {name!r}",
        "unknown_code_provider",
    )
