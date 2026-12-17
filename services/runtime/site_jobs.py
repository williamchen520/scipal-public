"""B2b: central site job queue, leases and runner tokens.

SiteRunner never connects to the database. It claims a job through an
outbound HTTP request authenticated by a per-site runner token, then posts a
completion result. The queue stores the signed bundle; the site verifies it.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.operations import OperationError, OperationRegistry

TOKEN_PREFIX = "srt_"
JOB_ID_PREFIX = "sitejob_"
SHELL_KEYS = {"command", "shell", "argv", "script"}
LEASE_SECONDS = 120


class SiteJobError(ValueError):
    def __init__(self, message: str, code: str = "policy_denied") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def token_hash(token: str) -> str:
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()


def _json(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
    return {}


class SiteJobStore(Protocol):
    def issue_token(self, workspace_id: str, site_id: str, token_digest: str, actor: str) -> dict[str, Any]: ...
    def site_for_token(self, token_digest: str) -> dict[str, Any] | None: ...
    def enqueue(self, job: dict[str, Any], actor: str) -> dict[str, Any]: ...
    def claim(self, workspace_id: str, site_id: str, lease_seconds: int) -> dict[str, Any] | None: ...
    def complete(self, job_id: str, result: dict[str, Any]) -> dict[str, Any] | None: ...
    def get(self, workspace_id: str, job_id: str) -> dict[str, Any] | None: ...
    def find_by_idempotency(self, workspace_id: str, idempotency_key: str) -> dict[str, Any] | None: ...


class PostgresSiteJobStore:
    @staticmethod
    def _row(row) -> dict[str, Any] | None:
        if row is None:
            return None
        value = dict(row)
        if "bundle_json" in value:
            value["bundle"] = _json(value.pop("bundle_json"))
        if "result_json" in value:
            value["result"] = _json(value.pop("result_json"))
        for key in ("created_at", "updated_at", "started_at", "finished_at", "lease_until"):
            if value.get(key) is not None and hasattr(value[key], "isoformat"):
                value[key] = value[key].isoformat()
        return value

    def issue_token(self, workspace_id: str, site_id: str, token_digest: str, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO site_runner_tokens "
                "(token_hash,workspace_id,site_id,created_by) VALUES (%s,%s,%s,%s) "
                "ON CONFLICT (token_hash) DO NOTHING RETURNING *",
                (token_digest, workspace_id, site_id, actor),
            ).fetchone()
            pg.commit()
        return self._row(row) or {}

    def site_for_token(self, token_digest: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT workspace_id, site_id FROM site_runner_tokens "
                "WHERE token_hash=%s AND revoked_at IS NULL", (token_digest,),
            ).fetchone()
        return dict(row) if row else None

    def enqueue(self, job: dict[str, Any], actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO site_jobs "
                "(job_id,workspace_id,site_id,status,bundle_json,created_by,created_at,updated_at) "
                "VALUES (%s,%s,%s,'queued',%s::jsonb,%s,now(),now()) "
                "ON CONFLICT (job_id) DO NOTHING RETURNING *",
                (job["job_id"], job["workspace_id"], job["site_id"],
                 json.dumps(job["bundle"], ensure_ascii=False), actor),
            ).fetchone()
            pg.commit()
        return self._row(row) or {}

    def claim(self, workspace_id: str, site_id: str, lease_seconds: int) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE site_jobs SET status='running', attempt=attempt+1, "
                "lease_owner=%s, lease_until=now()+make_interval(secs=>%s), "
                "started_at=COALESCE(started_at, now()), updated_at=now() "
                "WHERE job_id = ("
                "  SELECT job_id FROM site_jobs "
                "  WHERE workspace_id=%s AND site_id=%s "
                "    AND (status='queued' OR (status='running' AND lease_until < now())) "
                "  ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1"
                ") RETURNING *",
                (f"{workspace_id}:{site_id}", lease_seconds, workspace_id, site_id),
            ).fetchone()
            pg.commit()
        return self._row(row)

    def complete(self, job_id: str, result: dict[str, Any]) -> dict[str, Any] | None:
        status = str(result.get("status") or "failed")
        if status not in {"completed", "failed", "cancelled"}:
            status = "failed"
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE site_jobs SET status=%s, result_json=%s::jsonb, "
                "error_code=%s, error_message=%s, lease_until=NULL, finished_at=now(), updated_at=now() "
                "WHERE job_id=%s AND status IN ('queued','running') RETURNING *",
                (status, json.dumps(result, ensure_ascii=False),
                 str(result.get("error_code") or ""), str(result.get("error_message") or "")[:1000], job_id),
            ).fetchone()
            if row is None:
                row = pg.execute("SELECT * FROM site_jobs WHERE job_id=%s", (job_id,)).fetchone()
            pg.commit()
        return self._row(row)

    def get(self, workspace_id: str, job_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM site_jobs WHERE workspace_id=%s AND job_id=%s", (workspace_id, job_id)
            ).fetchone()
        return self._row(row)

    def find_by_idempotency(self, workspace_id: str, idempotency_key: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM site_jobs "
                "WHERE workspace_id=%s AND bundle_json->'run_request'->>'idempotency_key'=%s "
                "ORDER BY created_at LIMIT 1",
                (workspace_id, idempotency_key),
            ).fetchone()
        return self._row(row)


class SiteJobRegistry:
    def __init__(
        self,
        store: SiteJobStore | None = None,
        operations: OperationRegistry | None = None,
    ) -> None:
        self.store = store or PostgresSiteJobStore()
        self.operations = operations

    def _find_site_job(self, workspace_id: str, idempotency_key: str) -> dict[str, Any] | None:
        finder = getattr(self.store, "find_by_idempotency", None)
        if not callable(finder):
            return None
        row = finder(workspace_id, idempotency_key)
        return row if isinstance(row, dict) else None

    def issue_token(self, workspace_id: str, site_id: str, actor: str) -> dict[str, Any]:
        if not str(workspace_id or "").strip() or not str(site_id or "").strip():
            raise SiteJobError("workspace_id and site_id are required", "invalid_request")
        token = TOKEN_PREFIX + secrets.token_urlsafe(32)
        row = self.store.issue_token(workspace_id, site_id, token_hash(token), actor)
        return {"site_id": site_id, "token": token, "token_hash": str(row.get("token_hash") or "")}

    def enqueue(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        site_id = str(payload.get("site_id") or "").strip()
        bundle = payload.get("bundle")
        if not site_id or not isinstance(bundle, dict):
            raise SiteJobError("site_id and bundle are required", "invalid_request")
        if SHELL_KEYS.intersection(bundle):
            raise SiteJobError("arbitrary shell fields are not allowed", "shell_escape_denied")
        if str(bundle.get("site_id") or "") != site_id:
            raise SiteJobError("bundle site does not match the job site", "site_mismatch")
        if str(bundle.get("workspace_id") or "") != workspace_id:
            raise SiteJobError("bundle workspace does not match", "workspace_mismatch")
        if not str(bundle.get("plan_hash") or "").startswith("sha256:"):
            raise SiteJobError("bundle plan_hash is required", "invalid_plan_hash")
        if not str(bundle.get("bundle_signature") or "").startswith("ed25519:"):
            raise SiteJobError("bundle must be signed", "bundle_signature_missing")
        job = {
            "job_id": JOB_ID_PREFIX + uuid.uuid4().hex[:16],
            "workspace_id": workspace_id,
            "site_id": site_id,
            "bundle": bundle,
        }
        operation = None
        if self.operations is not None:
            run_request = bundle.get("run_request")
            if not isinstance(run_request, dict):
                raise SiteJobError("bundle run_request is required", "invalid_request")
            request_key = str(run_request.get("idempotency_key") or "").strip()
            if not request_key:
                raise SiteJobError("run_request.idempotency_key is required", "invalid_request")
            run_id = str(run_request.get("run_id") or "").strip()
            if not run_id:
                raise SiteJobError("run_request.run_id is required", "invalid_request")
            tool_key = f"{run_request.get('tool_id') or ''}@{run_request.get('tool_version') or ''}"
            raw_bundle = json.dumps(
                bundle, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            try:
                reserved = self.operations.create_or_get(
                    workspace_id,
                    actor,
                    {
                        "task_id": run_id,
                        "attempt_id": str(run_request.get("correlation_id") or ""),
                        "tool_release_id": tool_key,
                        "effect_class": "external_side_effect",
                        "idempotency_key": "site:" + request_key,
                        "input_digest": "sha256:" + hashlib.sha256(raw_bundle).hexdigest(),
                    },
                )
            except OperationError as exc:
                raise SiteJobError(str(exc), exc.code) from exc
            operation = reserved.get("operation") or {}
            receipt = operation.get("receipt_json") or {}
            if isinstance(receipt, str):
                try:
                    receipt = json.loads(receipt)
                except ValueError:
                    receipt = {}
            stored_job_id = str((receipt or {}).get("site_job_id") or "") if isinstance(receipt, dict) else ""
            if stored_job_id:
                existing = self.store.get(workspace_id, stored_job_id)
                if existing is not None:
                    return existing
                raise SiteJobError("site job receipt is missing its job", "operation_receipt_missing")
            status = str(operation.get("status") or "")
            if status in {"failed", "cancelled", "compensated"}:
                raise SiteJobError(f"site job operation is {status}", "operation_terminal")
            if status in {
                "committed", "dispatched", "acknowledged", "unknown_outcome", "needs_reconcile",
            }:
                existing = self._find_site_job(workspace_id, request_key)
                if existing is not None:
                    self.operations.mark(
                        workspace_id,
                        str(operation.get("operation_id") or ""),
                        "committed",
                        receipt={"site_job_id": str(existing.get("job_id") or "")},
                        external_operation_id=str(existing.get("job_id") or ""),
                    )
                    return existing
                if status == "committed":
                    raise SiteJobError("committed site job operation has no receipt", "operation_receipt_missing")
                if status in {"dispatched", "acknowledged"}:
                    self.operations.mark(
                        workspace_id, str(operation.get("operation_id") or ""), "unknown_outcome"
                    )
                raise SiteJobError("site job operation outcome is unknown", "unknown_outcome")
            if status == "requested":
                self.operations.mark(
                    workspace_id, str(operation.get("operation_id") or ""), "dispatched"
                )
        try:
            row = self.store.enqueue(job, actor)
        except Exception:
            if self.operations is not None and operation is not None:
                self.operations.mark(
                    workspace_id, str(operation.get("operation_id") or ""), "unknown_outcome"
                )
            raise
        if self.operations is not None and operation is not None:
            self.operations.mark(
                workspace_id,
                str(operation.get("operation_id") or ""),
                "committed",
                receipt={"site_job_id": str((row or {}).get("job_id") or job["job_id"])},
                external_operation_id=str((row or {}).get("job_id") or job["job_id"]),
            )
        return row

    def claim(self, token: str, lease_seconds: int = LEASE_SECONDS) -> dict[str, Any] | None:
        token = str(token or "").strip()
        if not token:
            raise SiteJobError("runner token is required", "invalid_site_token")
        site = self.store.site_for_token(token_hash(token))
        if site is None:
            raise SiteJobError("invalid runner token", "invalid_site_token")
        return self.store.claim(str(site["workspace_id"]), str(site["site_id"]), int(lease_seconds))

    def complete(self, token: str, job_id: str, result: dict[str, Any]) -> dict[str, Any]:
        token = str(token or "").strip()
        site = self.store.site_for_token(token_hash(token)) if token else None
        if site is None:
            raise SiteJobError("invalid runner token", "invalid_site_token")
        job = self.store.get(str(site["workspace_id"]), job_id)
        if job is None:
            raise SiteJobError("site job not found", "job_not_found")
        if str(job.get("site_id") or "") != str(site.get("site_id") or ""):
            raise SiteJobError("job belongs to another site", "site_mismatch")
        result = result if isinstance(result, dict) else {}
        return self.store.complete(job_id, result) or {}

    def get(self, workspace_id: str, job_id: str) -> dict[str, Any] | None:
        return self.store.get(workspace_id, job_id)
