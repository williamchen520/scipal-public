"""E3 execution backend contract and peripheral-device capabilities.

The existing BioRunnerPort implementations remain the execution engine. This
module adds a small backend registry, capability matching and a normalized
device contract around them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from services.runtime.bio_runner import FixtureBioRunner
from services.runtime.execution_sites import ExecutionSite


class ExecutionBackendError(ValueError):
    def __init__(self, message: str, code: str = "backend_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class BackendCapabilities:
    kind: str
    features: frozenset[str] = field(default_factory=frozenset)
    device: bool = False
    cancel: bool = True
    stream: bool = False

    def supports(self, requirements: dict[str, Any] | None = None) -> bool:
        if not requirements:
            return True
        for key, value in requirements.items():
            if key == "device":
                if bool(value) != self.device:
                    return False
            elif key == "cancel":
                if bool(value) and not self.cancel:
                    return False
            elif key == "stream":
                if bool(value) and not self.stream:
                    return False
            elif key not in self.features:
                return False
        return True


class ExecutionBackend(Protocol):
    kind: str

    def capabilities(self) -> BackendCapabilities: ...
    def submit(self, request): ...
    def status(self, runner_job_id: str): ...
    def collect(self, runner_job_id: str): ...
    def cancel(self, runner_job_id: str): ...


def classify_backend_error(exc: Exception) -> str:
    code = str(getattr(exc, "code", "") or "")
    if code:
        return code
    text = str(exc or "").lower()
    if "unknown_outcome" in text or "outcome is unknown" in text:
        return "unknown_outcome"
    if "not found" in text:
        return "job_not_found"
    if "not complete" in text or "result is missing" in text:
        return "not_ready"
    if "invalid" in text or "required" in text:
        return "invalid_request"
    return "backend_error"


class RunnerExecutionBackend:
    def __init__(
        self,
        runner: Any,
        *,
        kind: str = "",
        capabilities: BackendCapabilities | None = None,
    ) -> None:
        self.runner = runner
        self.kind = str(kind or getattr(runner, "kind", "") or "backend")
        self._capabilities = capabilities or BackendCapabilities(kind=self.kind)

    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    def _call(self, method: str, *args):
        try:
            return getattr(self.runner, method)(*args)
        except ExecutionBackendError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize backend failures
            raise ExecutionBackendError(
                str(exc), classify_backend_error(exc),
            ) from exc

    def submit(self, request):
        return self._call("submit", request)

    def status(self, runner_job_id: str):
        return self._call("status", runner_job_id)

    def collect(self, runner_job_id: str):
        return self._call("collect", runner_job_id)

    def cancel(self, runner_job_id: str):
        return self._call("cancel", runner_job_id)


class LocalExecutionBackend(RunnerExecutionBackend):
    def __init__(self, runner: Any | None = None) -> None:
        super().__init__(
            runner or FixtureBioRunner(auto_complete=True),
            kind="local",
            capabilities=BackendCapabilities(
                kind="local",
                features=frozenset({"local", "artifacts"}),
            ),
        )


class NextflowExecutionBackend(RunnerExecutionBackend):
    def __init__(self, runner: Any) -> None:
        super().__init__(
            runner,
            kind="nextflow",
            capabilities=BackendCapabilities(
                kind="nextflow",
                features=frozenset({"nextflow", "artifacts"}),
            ),
        )


class ExecutionBackendRegistry:
    def __init__(self) -> None:
        self._backends: dict[str, ExecutionBackend] = {}

    def register(self, backend: ExecutionBackend, *, replace: bool = False) -> None:
        kind = str(backend.kind or "").strip()
        if not kind:
            raise ExecutionBackendError("backend kind is required", "invalid_request")
        if kind in self._backends and not replace:
            raise ExecutionBackendError(f"backend already registered: {kind}", "duplicate_backend")
        self._backends[kind] = backend

    def get(self, kind: str) -> ExecutionBackend:
        backend = self._backends.get(str(kind or ""))
        if backend is None:
            raise ExecutionBackendError(f"backend not registered: {kind}", "backend_not_registered")
        return backend

    def list(self) -> list[str]:
        return sorted(self._backends)

    def resolve(
        self,
        *,
        requirements: dict[str, Any] | None = None,
        device: bool = False,
        runner_kind: str = "",
    ) -> ExecutionBackend:
        for kind in self.list():
            backend = self._backends[kind]
            if runner_kind and kind != runner_kind:
                continue
            caps = backend.capabilities()
            if device and not caps.device:
                continue
            if caps.supports(requirements):
                return backend
        raise ExecutionBackendError(
            "no execution backend satisfies the requested capabilities",
            "no_matching_backend",
        )


@dataclass(frozen=True)
class PeripheralDeviceContract:
    site_id: str
    workspace_id: str
    runner_kind: str
    status: str
    capabilities: dict[str, Any] = field(default_factory=dict)
    allowed_tool_ids: tuple[str, ...] = ()
    allowed_data_classes: tuple[str, ...] = ()
    data_mounts: tuple[dict[str, Any], ...] = ()
    egress_policy: str = "artifact_only"

    @classmethod
    def from_site(cls, site: ExecutionSite | dict[str, Any]) -> "PeripheralDeviceContract":
        if isinstance(site, dict):
            site = ExecutionSite(
                workspace_id=str(site.get("workspace_id") or ""),
                site_id=str(site.get("site_id") or ""),
                kind=str(site.get("kind") or "workstation"),
                runner_kind=str(site.get("runner_kind") or "local"),
                trust_zone=str(site.get("trust_zone") or "local"),
                status=str(site.get("status") or "online"),
                capabilities=site.get("capabilities") or {},
                data_mounts=site.get("data_mounts") or [],
                allowed_data_classes=site.get("allowed_data_classes") or ["public"],
                allowed_tool_ids=site.get("allowed_tool_ids") or [],
                egress_policy=str(site.get("egress_policy") or "artifact_only"),
            )
        return cls(
            site_id=site.site_id,
            workspace_id=site.workspace_id,
            runner_kind=site.runner_kind,
            status=site.status,
            capabilities=dict(site.capabilities),
            allowed_tool_ids=tuple(site.allowed_tool_ids),
            allowed_data_classes=tuple(site.allowed_data_classes),
            data_mounts=tuple(dict(item) for item in site.data_mounts),
            egress_policy=site.egress_policy,
        )

    def supports_tool(self, tool_key: str) -> bool:
        return not self.allowed_tool_ids or str(tool_key) in self.allowed_tool_ids

    def accepts_data_class(self, data_class: str) -> bool:
        return str(data_class) in self.allowed_data_classes

    def requirements(self) -> dict[str, Any]:
        return {"device": True, "local": False}
