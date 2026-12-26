"""Short-lived scoped grants for TS Agent tool-gateway calls."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

from services.agents.ts_agent_policy import allowed_tools, authorize_tool_call
from services.security.agent_authorization import (
    auth_required,
    authorize_actor_action,
    resolve_principal,
)
from services.runtime.bio_context import STAGES

KEY_ENV = "SCIPAL_TS_AGENT_GATEWAY_KEY"
DEFAULT_TTL_SECONDS = 900
MAX_TTL_SECONDS = 86400


class GrantError(ValueError):
    def __init__(self, message: str, code: str = "grant_error") -> None:
        super().__init__(message)
        self.code = code


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _key(secret: str | None = None) -> bytes:
    value = secret or os.environ.get(KEY_ENV, "")
    if not value:
        raise GrantError("gateway grant key is not configured", "gateway_key_missing")
    return value.encode("utf-8")


def _sign(payload: str, secret: str | None = None) -> str:
    digest = hmac.new(_key(secret), payload.encode("ascii"), hashlib.sha256).digest()
    return _b64(digest)


def issue_gateway_grant(
    *,
    workspace_id: str,
    task_id: str,
    run_id: str = "",
    context_digest: str,
    stage: str,
    allowed_tools_for_grant: list[str] | tuple[str, ...] | None = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    now: float | None = None,
    secret: str | None = None,
) -> str:
    if not str(workspace_id or "").strip() or not str(task_id or "").strip():
        raise GrantError("workspace_id and task_id are required", "invalid_grant_request")
    if not str(context_digest or "").strip():
        raise GrantError("context_digest is required", "invalid_grant_request")
    if stage not in STAGES:
        raise GrantError(f"unknown stage: {stage}", "invalid_grant_request")
    ttl = max(1, min(int(ttl_seconds), MAX_TTL_SECONDS))
    issued = int(now if now is not None else time.time())
    tools = list(
        allowed_tools_for_grant
        if allowed_tools_for_grant is not None
        else allowed_tools(stage)
    )
    payload = {
        "v": 1,
        "iss": "scipal",
        "sub": "ts_agent",
        "workspace_id": workspace_id,
        "task_id": task_id,
        "run_id": run_id,
        "context_digest": context_digest,
        "stage": stage,
        "allowed_tools": [str(item) for item in tools],
        "iat": issued,
        "exp": issued + ttl,
    }
    body = _b64(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return f"{body}.{_sign(body, secret)}"


def verify_gateway_grant(
    token: str, *, now: float | None = None, secret: str | None = None,
) -> dict[str, Any]:
    parts = str(token or "").split(".")
    if len(parts) != 2:
        raise GrantError("malformed gateway grant", "invalid_grant")
    body, signature = parts
    expected = _sign(body, secret)
    if not hmac.compare_digest(signature, expected):
        raise GrantError("gateway grant signature mismatch", "invalid_grant")
    try:
        payload = json.loads(_unb64(body).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - malformed grant
        raise GrantError("gateway grant payload is invalid", "invalid_grant") from exc
    for field in ("workspace_id", "task_id", "context_digest", "stage", "exp"):
        if not payload.get(field):
            raise GrantError(f"gateway grant missing {field}", "invalid_grant")
    if payload.get("stage") not in STAGES:
        raise GrantError("gateway grant stage is invalid", "invalid_grant")
    current = now if now is not None else time.time()
    if int(payload["exp"]) <= int(current):
        raise GrantError("gateway grant has expired", "grant_expired")
    return payload


def authorize_grant_tool(grant: dict[str, Any], tool_id: str, *, principal=None) -> dict[str, Any]:
    decision = authorize_tool_call(str(grant.get("stage") or ""), tool_id)
    resolved_principal = resolve_principal(principal)
    if resolved_principal is None and auth_required():
        return {
            **decision,
            "allowed": False,
            "reason": "principal_required",
            "actor_kind": "",
        }
    if resolved_principal is not None:
        actor_decision = authorize_actor_action(
            resolved_principal,
            "tool.call",
            stage=str(grant.get("stage") or ""),
            tool_id=tool_id,
        )
        if not actor_decision.get("allowed"):
            return {
                **decision,
                "allowed": False,
                "reason": actor_decision["reason"],
                "actor_kind": actor_decision.get("actor_kind", ""),
            }
    if not decision.get("allowed"):
        return decision
    allowed = {str(item) for item in grant.get("allowed_tools") or []}
    if tool_id not in allowed:
        return {
            "allowed": False,
            "stage": grant.get("stage"),
            "tool_id": tool_id,
            "level": decision.get("level", ""),
            "reason": "not_in_grant_allowlist",
        }
    return decision
