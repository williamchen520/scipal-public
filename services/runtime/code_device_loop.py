"""E16: code-authoring -> peripheral-device execution loop.

The loop connects an approved, tested code derivation to a registered
peripheral execution site. It reuses the existing signed site bundle and
SiteRunner verification path; no hardware protocol is hard-coded here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from services.runtime.execution_backend import PeripheralDeviceContract
from services.runtime.site_contract_bridge import build_signed_contract_bundle
from services.runtime.site_runner import SiteRunner
from services.runtime.site_runner import SiteRunnerError
from services.runtime.site_bundle import SiteBundleError


class CodeDeviceLoopError(ValueError):
    def __init__(self, message: str, code: str = "code_device_loop_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass
class CodeDeviceExecution:
    execution_id: str
    workspace_id: str
    site_id: str
    derivation_id: str
    code_digest: str
    run_id: str
    idempotency_key: str
    runner_job_id: str
    status: str
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    duplicate: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "workspace_id": self.workspace_id,
            "site_id": self.site_id,
            "derivation_id": self.derivation_id,
            "code_digest": self.code_digest,
            "run_id": self.run_id,
            "idempotency_key": self.idempotency_key,
            "runner_job_id": self.runner_job_id,
            "status": self.status,
            "artifacts": self.artifacts,
            "duplicate": self.duplicate,
        }


class CodeDeviceLoop:
    def __init__(
        self,
        *,
        code_workspaces,
        site_registry,
        private_key,
        public_key,
        scratch_root: str,
        runner,
    ) -> None:
        self.code_workspaces = code_workspaces
        self.site_registry = site_registry
        self.private_key = private_key
        self.public_key = public_key
        self.scratch_root = str(scratch_root)
        self.runner = runner
        self._site_runners: dict[str, SiteRunner] = {}
        self._executions: dict[str, CodeDeviceExecution] = {}
        self._by_idempotency: dict[tuple[str, str], str] = {}

    def _site_runner(self, site: dict[str, Any]) -> SiteRunner:
        site_id = str(site.get("site_id") or "")
        current = self._site_runners.get(site_id)
        if current is None:
            current = SiteRunner(site, self.public_key, self.scratch_root, self.runner)
            self._site_runners[site_id] = current
        return current

    def submit(
        self,
        *,
        workspace_id: str,
        actor: str,
        site_id: str,
        derivation_id: str,
        request,
        contract: dict[str, Any],
        data_assets: list[dict[str, Any]],
        plan_hash: str,
        output_contract: dict[str, Any] | None = None,
    ) -> CodeDeviceExecution:
        derivation = self.code_workspaces.get_derivation(workspace_id, derivation_id)
        if derivation is None:
            raise CodeDeviceLoopError("code derivation not found", "code_not_found")
        if derivation.get("test_status") != "passed":
            raise CodeDeviceLoopError("code tests must pass before device execution", "tests_not_passed")
        if derivation.get("status") != "approved":
            raise CodeDeviceLoopError("code derivation is not approved", "code_not_approved")
        site = self.site_registry.get_site(workspace_id, site_id)
        if site is None:
            raise CodeDeviceLoopError("peripheral device not registered", "device_not_registered")
        device = PeripheralDeviceContract.from_site(site)
        if device.status != "online":
            raise CodeDeviceLoopError("peripheral device is offline", "device_offline")
        tool_key = f"{getattr(request, 'tool_id', '')}@{getattr(request, 'tool_version', '')}"
        if not device.supports_tool(tool_key):
            raise CodeDeviceLoopError("tool is not allowed on the device", "tool_not_allowed")
        for asset in data_assets:
            if not device.accepts_data_class(str(asset.get("data_class") or "")):
                raise CodeDeviceLoopError("data class is not allowed on the device", "data_class_denied")
        idempotency_key = str(getattr(request, "idempotency_key", "") or "")
        key = (workspace_id, idempotency_key)
        if idempotency_key and key in self._by_idempotency:
            existing = self._executions[self._by_idempotency[key]]
            return CodeDeviceExecution(**{**existing.as_dict(), "duplicate": True})
        bundle = build_signed_contract_bundle(
            request=request,
            contract=contract,
            site_id=site_id,
            data_assets=data_assets,
            plan_hash=plan_hash,
            private_key=self.private_key,
            output_contract=output_contract,
        )
        try:
            audit = self._site_runner(site).submit(bundle)
        except (SiteRunnerError, SiteBundleError) as exc:
            raise CodeDeviceLoopError(str(exc), getattr(exc, "code", "submit_failed")) from exc
        runner_job_id = str(audit.get("runner_job_id") or "")
        execution = CodeDeviceExecution(
            execution_id=str(audit.get("run_id") or getattr(request, "run_id", "")),
            workspace_id=workspace_id,
            site_id=site_id,
            derivation_id=derivation_id,
            code_digest=str(derivation.get("code_digest") or derivation.get("patch_hash") or ""),
            run_id=str(getattr(request, "run_id", "")),
            idempotency_key=idempotency_key,
            runner_job_id=runner_job_id,
            status=str(audit.get("status") or "queued"),
        )
        self._executions[runner_job_id] = execution
        if idempotency_key:
            self._by_idempotency[key] = runner_job_id
        return execution

    def status(self, runner_job_id: str) -> CodeDeviceExecution:
        execution = self._execution(runner_job_id)
        runner = self._site_runners.get(execution.site_id)
        if runner is None:
            raise CodeDeviceLoopError("device execution is not connected", "device_offline")
        try:
            result = runner.status(runner_job_id)
        except (SiteRunnerError, SiteBundleError) as exc:
            raise CodeDeviceLoopError(str(exc), getattr(exc, "code", "status_failed")) from exc
        return self._with_status(execution, str(result.status))

    def collect(self, runner_job_id: str) -> CodeDeviceExecution:
        execution = self._execution(runner_job_id)
        runner = self._site_runners.get(execution.site_id)
        if runner is None:
            raise CodeDeviceLoopError("device execution is not connected", "device_offline")
        try:
            result = runner.collect(runner_job_id)
        except (SiteRunnerError, SiteBundleError) as exc:
            raise CodeDeviceLoopError(str(exc), getattr(exc, "code", "collect_failed")) from exc
        return self._with_status(
            execution,
            str(result.status),
            artifacts=[dict(item.__dict__) for item in result.artifact_refs],
        )

    def cancel(self, runner_job_id: str) -> CodeDeviceExecution:
        execution = self._execution(runner_job_id)
        runner = self._site_runners.get(execution.site_id)
        if runner is None:
            raise CodeDeviceLoopError("device execution is not connected", "device_offline")
        try:
            result = runner.cancel(runner_job_id)
        except (SiteRunnerError, SiteBundleError) as exc:
            raise CodeDeviceLoopError(str(exc), getattr(exc, "code", "cancel_failed")) from exc
        return self._with_status(execution, str(result.status))

    def _execution(self, runner_job_id: str) -> CodeDeviceExecution:
        execution = self._executions.get(runner_job_id)
        if execution is None:
            raise CodeDeviceLoopError("execution not found", "execution_not_found")
        return execution

    def _with_status(
        self, execution: CodeDeviceExecution, status: str, *, artifacts: list[dict[str, Any]] | None = None,
    ) -> CodeDeviceExecution:
        updated = CodeDeviceExecution(
            **{
                **execution.as_dict(),
                "status": status,
                "artifacts": artifacts if artifacts is not None else execution.artifacts,
                "duplicate": False,
            }
        )
        self._executions[updated.runner_job_id] = updated
        return updated
