"""B2: SiteRunner local/server security kernel.

SiteRunner verifies a signed bundle, checks data locality and read-only mount
policy, records an audit envelope, then delegates execution to a BioRunnerPort.
It opens no listening server and does not accept arbitrary shell commands.

SiteRunner runs on the site and stays database-free. The central
SiteJobRegistry owns the durable Operation for site-job enqueue.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from services.agents.contracts import ArtifactRef
from services.runtime.bio_runner import RunRequest
from services.runtime.site_bundle import SiteBundleError, verify_bundle

RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,160}$")
PLAN_HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
FORBIDDEN_TOP_LEVEL = {"command", "shell", "argv", "script"}


class SiteRunnerError(ValueError):
    def __init__(self, message: str, code: str = "policy_denied") -> None:
        super().__init__(message)
        self.code = code


class SiteRunner:
    def __init__(self, site: dict[str, Any], public_key: Any, scratch_root: str | Path, runner: Any) -> None:
        self.site = dict(site)
        self.public_key = public_key
        self.scratch = Path(scratch_root).expanduser().resolve()
        self.scratch.mkdir(parents=True, exist_ok=True)
        self.runner = runner

    def verify(self, bundle: dict[str, Any]) -> dict[str, Any]:
        payload = verify_bundle(bundle, self.public_key)
        self._validate(payload)
        return payload

    def submit(self, bundle: dict[str, Any]) -> dict[str, Any]:
        payload = self.verify(bundle)
        request = self._request(payload)
        try:
            receipt = self.runner.submit(request)
        except Exception as exc:  # noqa: BLE001
            raise SiteRunnerError(f"site runner submit failed: {exc}", "runner_submit_failed") from exc
        audit = {
            "site_id": payload.get("site_id"),
            "run_id": payload.get("run_request", {}).get("run_id"),
            "plan_hash": payload.get("plan_hash"),
            "runner_job_id": receipt.runner_job_id,
            "status": receipt.status,
            "accepted": receipt.accepted,
        }
        self._audit(payload, audit)
        return audit

    def status(self, runner_job_id: str) -> Any:
        return self.runner.status(runner_job_id)

    def collect(self, runner_job_id: str) -> Any:
        return self.runner.collect(runner_job_id)

    def cancel(self, runner_job_id: str) -> Any:
        return self.runner.cancel(runner_job_id)

    def _validate(self, payload: dict[str, Any]) -> None:
        if FORBIDDEN_TOP_LEVEL.intersection(payload):
            raise SiteRunnerError("arbitrary shell fields are not allowed", "shell_escape_denied")
        site_id = str(self.site.get("site_id") or "")
        if payload.get("site_id") != site_id:
            raise SiteRunnerError("bundle site does not match this runner", "site_mismatch")
        workspace_id = str(self.site.get("workspace_id") or "")
        if payload.get("workspace_id") != workspace_id:
            raise SiteRunnerError("bundle workspace does not match this site", "workspace_mismatch")
        if self.site.get("status") != "online":
            raise SiteRunnerError("site is not online", "site_unavailable")
        plan_hash = str(payload.get("plan_hash") or "")
        if not PLAN_HASH_RE.match(plan_hash):
            raise SiteRunnerError("plan_hash must be sha256:<64 hex>", "invalid_plan_hash")
        data_assets = payload.get("input_data_assets") or []
        if not isinstance(data_assets, list):
            raise SiteRunnerError("input_data_assets must be a list", "invalid_bundle")
        for asset in data_assets:
            if not isinstance(asset, dict):
                raise SiteRunnerError("input data asset must be an object", "invalid_bundle")
            self._validate_asset(asset)
        request_data = payload.get("run_request") or {}
        if not isinstance(request_data, dict):
            raise SiteRunnerError("run_request must be an object", "invalid_bundle")
        tool_key = f"{request_data.get('tool_id') or ''}@{request_data.get('tool_version') or ''}"
        allowed_tools = self.site.get("allowed_tool_ids") or []
        if allowed_tools and tool_key not in allowed_tools:
            raise SiteRunnerError("tool is not allowed on this site", "site_allowlist_denied")
        output = payload.get("output_contract") or {}
        if not isinstance(output, dict):
            raise SiteRunnerError("output_contract must be an object", "invalid_bundle")
        manifest = str(output.get("manifest_path") or "result.json").strip()
        if not manifest or Path(manifest).is_absolute() or ".." in Path(manifest).parts:
            raise SiteRunnerError("output manifest must be a safe relative path", "invalid_output_contract")

    def _validate_asset(self, asset: dict[str, Any]) -> None:
        if str(asset.get("site_id") or "") != str(self.site.get("site_id") or ""):
            raise SiteRunnerError("data asset belongs to another site", "data_locality_denied")
        data_class = str(asset.get("data_class") or "")
        allowed = self.site.get("allowed_data_classes") or []
        if data_class not in allowed:
            raise SiteRunnerError("data class is not allowed on this site", "data_class_denied")
        path_text = str(asset.get("path") or "").strip()
        if not path_text:
            raise SiteRunnerError("data asset path is required", "invalid_bundle")
        path = Path(path_text).expanduser().resolve()
        mounts = self.site.get("data_mounts") or []
        for mount in mounts:
            if not isinstance(mount, dict) or mount.get("mode") != "ro":
                continue
            root_text = str(mount.get("path") or "").strip()
            if not root_text:
                continue
            root = Path(root_text).expanduser().resolve()
            if path == root or path.is_relative_to(root):
                return
        raise SiteRunnerError("data asset path is outside an allowed read-only mount", "data_mount_denied")

    def _request(self, payload: dict[str, Any]) -> RunRequest:
        data = payload.get("run_request") or {}
        if not isinstance(data, dict):
            raise SiteRunnerError("run_request must be an object", "invalid_bundle")
        refs = tuple(
            ArtifactRef(
                artifact_id=str(item.get("artifact_id") or ""),
                sha256=str(item.get("sha256") or ""),
                media_type=str(item.get("media_type") or ""),
                role=str(item.get("role") or "input"),
            )
            for item in (data.get("input_artifact_refs") or [])
            if isinstance(item, dict)
        )
        try:
            request = RunRequest(
                run_id=str(data.get("run_id") or ""),
                workspace_id=str(data.get("workspace_id") or ""),
                experiment_id=str(data.get("experiment_id") or ""),
                tool_id=str(data.get("tool_id") or ""),
                tool_version=str(data.get("tool_version") or ""),
                engine_ref=str(data.get("engine_ref") or ""),
                image_digest=str(data.get("image_digest") or ""),
                container_image=str(data.get("container_image") or ""),
                parameter_set_id=str(data.get("parameter_set_id") or ""),
                parameter_version=str(data.get("parameter_version") or ""),
                parameters=data.get("parameters") if isinstance(data.get("parameters"), dict) else {},
                input_artifact_refs=refs,
                data_class=str(data.get("data_class") or "raw"),
                idempotency_key=str(data.get("idempotency_key") or ""),
                correlation_id=str(data.get("correlation_id") or ""),
            )
        except Exception as exc:  # noqa: BLE001
            raise SiteRunnerError(f"invalid run request: {exc}", "invalid_run_request") from exc
        if not DIGEST_RE.match(request.image_digest):
            raise SiteRunnerError("image_digest must be sha256:<64 hex>", "invalid_image_digest")
        if request.workspace_id != str(self.site.get("workspace_id") or ""):
            raise SiteRunnerError("run request workspace does not match this site", "workspace_mismatch")
        return request

    def _audit(self, payload: dict[str, Any], receipt: dict[str, Any]) -> None:
        run_id = str(payload.get("run_request", {}).get("run_id") or "")
        if not RUN_ID_RE.match(run_id):
            raise SiteRunnerError("invalid run_id for audit", "invalid_run_id")
        directory = self.scratch / "site_audit" / run_id
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "bundle.json").write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
        )
        (directory / "receipt.json").write_text(
            json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
        )
