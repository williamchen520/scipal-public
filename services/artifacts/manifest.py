"""Artifact manifest: pointer catalog over separate content stores."""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from services.artifacts.policy import retention_for_mode, validate, validate_scope
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def _id() -> str:
    return "art_" + uuid.uuid4().hex[:16]


def content_hash(payload: str | bytes) -> str:
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hashlib.sha256(data).hexdigest()


def create_manifest(
    *,
    artifact_class: str,
    content_hash: str,
    storage_mode: str = "classified",
    visibility: str = "private",
    state: str = "draft",
    scope: str = "working",
    storage_ref: str = "",
    source_claim_ids: list[str] | None = None,
    source_evidence_ids: list[str] | None = None,
    workspace_id: str = "ws_default",
    owner_id: str = "local",
    environment_hash: str | None = None,
    test_status: str | None = None,
    license: str | None = None,
) -> dict[str, Any]:
    storage_mode = storage_mode or "classified"
    validate(storage_mode, state, artifact_class)
    validate_scope(scope)
    if storage_mode == "ephemeral" and state != "draft":
        raise ValueError("ephemeral outputs must stay draft")
    artifact_id = _id()
    with core_connection() as pg:
        row = pg.execute(
            "INSERT INTO artifact_manifest "
            "(artifact_id,artifact_class,storage_mode,visibility,state,scope,retention,content_hash,"
            "storage_ref,source_claim_ids,source_evidence_ids,workspace_id,owner_id,"
            "environment_hash,test_status,license) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s) "
            "RETURNING *",
            (
                artifact_id, artifact_class, storage_mode, visibility, state, scope,
                retention_for_mode(storage_mode), content_hash, storage_ref,
                json.dumps(source_claim_ids or []), json.dumps(source_evidence_ids or []),
                workspace_id, owner_id, environment_hash, test_status, license,
            ),
        ).fetchone()
        pg.commit()
    return dict(row)


def get_manifest(artifact_id: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute(
            "SELECT * FROM artifact_manifest WHERE artifact_id=%s", (artifact_id,)
        ).fetchone()
    return dict(row) if row else None


def list_manifests(*, owner_id: str = "", state: str = "", limit: int = 100) -> list[dict[str, Any]]:
    sql = "SELECT * FROM artifact_manifest WHERE 1=1"
    args: list[Any] = []
    if owner_id:
        sql += " AND owner_id=%s"
        args.append(owner_id)
    if state:
        sql += " AND state=%s"
        args.append(state)
    sql += " ORDER BY created_at DESC LIMIT %s"
    args.append(max(1, min(limit, 500)))
    with core_connection() as pg:
        return [dict(row) for row in pg.execute(sql, args).fetchall()]


def list_revisions(artifact_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT artifact_id,revision,content_hash,size_bytes,media_type,created_by,note,created_at "
            "FROM artifact_revisions WHERE artifact_id=%s ORDER BY revision",
            (artifact_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def add_revision(
    artifact_id: str, revision: int, content_hash: str, size_bytes: int,
    media_type: str, created_by: str, note: str = "",
) -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "INSERT INTO artifact_revisions "
            "(artifact_id,revision,content_hash,size_bytes,media_type,created_by,note) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
            (artifact_id, revision, content_hash, size_bytes, media_type, created_by, note),
        ).fetchone()
        pg.commit()
    return dict(row)


def append_event(artifact_id: str, action: str, actor: str, note: str = "") -> None:
    with core_connection() as pg:
        pg.execute(
            "INSERT INTO artifact_manifest_events (event_id,artifact_id,action,actor,note) "
            "VALUES (%s,%s,%s,%s,%s)",
            ("aevt_" + uuid.uuid4().hex[:16], artifact_id, action, actor, note),
        )
        pg.commit()


def list_events(artifact_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT event_id,artifact_id,action,actor,note,created_at "
            "FROM artifact_manifest_events WHERE artifact_id=%s "
            "ORDER BY created_at,event_id",
            (artifact_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_content_hash(artifact_id: str, content_hash: str) -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE artifact_manifest SET content_hash=%s,updated_at=now() "
            "WHERE artifact_id=%s RETURNING *",
            (content_hash, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.commit()
    return dict(row)


def set_storage_ref(artifact_id: str, storage_ref: str) -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE artifact_manifest SET storage_ref=%s,updated_at=now() "
            "WHERE artifact_id=%s RETURNING *",
            (storage_ref, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.commit()
    return dict(row)


def set_scope(artifact_id: str, scope: str, *, actor: str = "local") -> dict[str, Any]:
    validate_scope(scope)
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE artifact_manifest SET scope=%s,formalized_at=CASE WHEN %s='formal' THEN now() "
            "ELSE formalized_at END,formalized_by=CASE WHEN %s='formal' THEN %s ELSE formalized_by END,"
            "updated_at=now() WHERE artifact_id=%s RETURNING *",
            (scope, scope, scope, actor, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.execute(
            "INSERT INTO artifact_manifest_events (event_id,artifact_id,action,actor) "
            "VALUES (%s,%s,%s,%s)",
            ("aevt_" + uuid.uuid4().hex[:16], artifact_id, f"scope:{scope}", actor),
        )
        pg.commit()
    return dict(row)


def promote(
    artifact_id: str,
    *,
    storage_mode: str,
    source_claim_ids: list[str] | None = None,
    actor: str = "local",
) -> dict[str, Any]:
    """Promote a draft to accepted, optionally linking source claims."""
    validate(storage_mode, "accepted", "code")
    with core_connection() as pg:
        existing = pg.execute(
            "SELECT * FROM artifact_manifest WHERE artifact_id=%s FOR UPDATE", (artifact_id,)
        ).fetchone()
        if not existing:
            raise ValueError("artifact not found")
        if str(existing["scope"]) != "formal":
            raise ValueError("working artifact cannot be accepted; set scope=formal first")
        if str(existing["storage_mode"]) == "ephemeral" and storage_mode == "ephemeral":
            raise ValueError("ephemeral outputs cannot be accepted; move to private/classified")
        validate(storage_mode, "accepted", str(existing["artifact_class"]))
        claim_ids = list(source_claim_ids or [])
        set_search_path(pg, "claims")
        if not claim_ids:
            raise ValueError("formal artifacts require at least one source claim")
        rows = pg.execute(
            "SELECT claim_id,scope,status,claim_text FROM claim_cards WHERE claim_id = ANY(%s)",
            (claim_ids,),
        ).fetchall()
        found = {str(r["claim_id"]) for r in rows}
        missing = sorted(set(claim_ids) - found)
        if missing:
            raise ValueError(f"source claims not found: {missing}")
        working = [str(r["claim_id"]) for r in rows if str(r["scope"]) != "formal"]
        if working:
            raise ValueError(f"source claims are not formal: {sorted(working)}")
        not_accepted = [str(r["claim_id"]) for r in rows if str(r["status"]) != "accepted"]
        if not_accepted:
            raise ValueError(f"source claims are not accepted: {sorted(not_accepted)}")
        claim_hashes = {
            str(r["claim_id"]): content_hash(str(r["claim_text"]))
            for r in rows
        }
        row = pg.execute(
            "UPDATE artifact_manifest SET storage_mode=%s,retention=%s,state='accepted',"
            "source_claim_ids=%s::jsonb,source_claim_hashes=%s::jsonb,"
            "updated_at=now() WHERE artifact_id=%s RETURNING *",
            (
                storage_mode, retention_for_mode(storage_mode),
                json.dumps(claim_ids), json.dumps(claim_hashes), artifact_id,
            ),
        ).fetchone()
        pg.execute(
            "INSERT INTO artifact_manifest_events (event_id,artifact_id,action,actor) "
            "VALUES (%s,%s,'promoted',%s)",
            ("aevt_" + uuid.uuid4().hex[:16], artifact_id, actor),
        )
        pg.commit()
    return dict(row)
