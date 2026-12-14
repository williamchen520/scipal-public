"""API idempotency keys for retry-safe POST endpoints."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from services.db.pg_pool import core_connection

SCOPE_PROPOSAL_DRAFT = "claim_proposal.draft.create"
SCOPE_RAG_EVIDENCE = "rag.evidence.append"
SCOPE_RAG_ARTIFACT = "rag.artifact.append"
SCOPE_RAG_ADJUDICATION = "rag.adjudication.create"
SCOPE_RAG_CONFLICT = "rag.conflict.create"


class IdempotencyConflict(RuntimeError):
    pass


class IdempotencyInProgress(RuntimeError):
    pass


def request_hash(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def begin(*, scope: str, key: str, digest: str) -> dict[str, Any] | None:
    """Claim a key. Returns a completed response, or None when the caller may run."""
    with core_connection() as conn:
        inserted = conn.execute(
            "INSERT INTO api_idempotency (scope,key,request_hash,status) "
            "VALUES (%s,%s,%s,'in_progress') "
            "ON CONFLICT (scope,key) DO NOTHING RETURNING scope",
            (scope, key, digest),
        ).fetchone()
        if inserted:
            return None
        row = conn.execute(
            "SELECT request_hash,status,response_json FROM api_idempotency "
            "WHERE scope=%s AND key=%s",
            (scope, key),
        ).fetchone()
    if not row or row["request_hash"] != digest:
        raise IdempotencyConflict("Idempotency-Key reused with a different request")
    if row["status"] == "completed":
        return row["response_json"] or {}
    raise IdempotencyInProgress("request is still in progress")


def execute(*, scope: str, key: str, payload: dict[str, Any], action):
    """Run action once per key; return the stored response on replay."""
    replay = begin(scope=scope, key=key, digest=request_hash(payload))
    if replay is not None:
        return replay
    try:
        response = action()
    except Exception:
        fail(scope=scope, key=key)
        raise
    complete(scope=scope, key=key, response=response)
    return response


def complete(*, scope: str, key: str, response: dict[str, Any]) -> None:
    with core_connection() as conn:
        conn.execute(
            "UPDATE api_idempotency SET status='completed',response_json=%s::jsonb,updated_at=now() "
            "WHERE scope=%s AND key=%s",
            (json.dumps(response, ensure_ascii=False), scope, key),
        )


def fail(*, scope: str, key: str) -> None:
    with core_connection() as conn:
        conn.execute(
            "DELETE FROM api_idempotency WHERE scope=%s AND key=%s AND status='in_progress'",
            (scope, key),
        )
