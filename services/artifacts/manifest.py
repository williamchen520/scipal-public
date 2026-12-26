"""Artifact manifest: pointer catalog over separate content stores."""
from __future__ import annotations

import hashlib
import json
import uuid
from contextlib import contextmanager
from typing import Any

from services.artifacts.policy import retention_for_mode, validate, validate_scope
from services.claims.snapshot import get_claim_snapshot
from services.governance.audit import append_audit, new_event
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


@contextmanager
def _pg():
    with core_connection() as pg:
        set_search_path(pg, "publication")
        yield pg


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
    source_claim_snapshots: dict[str, dict[str, Any]] | None = None,
    source_evidence_ids: list[str] | None = None,
    workspace_id: str = "ws_default",
    owner_id: str = "local",
    environment_hash: str | None = None,
    test_status: str | None = None,
    license: str | None = None,
) -> dict[str, Any]:
    from services.security.enforcement import require_service_authorization

    require_service_authorization("write")
    storage_mode = storage_mode or "classified"
    validate(storage_mode, state, artifact_class)
    validate_scope(scope)
    if storage_mode == "ephemeral" and state != "draft":
        raise ValueError("ephemeral outputs must stay draft")
    artifact_id = _id()
    claim_ids = [str(item) for item in (source_claim_ids or [])]
    if source_claim_snapshots is None:
        source_claim_snapshots = {}
        for claim_id in claim_ids:
            snapshot = get_claim_snapshot(claim_id)
            if snapshot:
                source_claim_snapshots[claim_id] = snapshot.to_source()
    with _pg() as pg:
        row = pg.execute(
            "INSERT INTO publication.artifact_manifest "
            "(artifact_id,artifact_class,storage_mode,visibility,state,scope,retention,content_hash,"
            "storage_ref,source_claim_ids,source_claim_hashes,source_claim_snapshots,source_evidence_ids,workspace_id,owner_id,"
            "environment_hash,test_status,license) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s) "
            "ON CONFLICT (artifact_id) DO NOTHING RETURNING *",
            (
                artifact_id, artifact_class, storage_mode, visibility, state, scope,
                retention_for_mode(storage_mode), content_hash, storage_ref,
                json.dumps(claim_ids), json.dumps({cid: source_claim_snapshots.get(cid, {}).get("content_hash", "") for cid in claim_ids}),
                json.dumps(source_claim_snapshots), json.dumps(source_evidence_ids or []),
                workspace_id, owner_id, environment_hash, test_status, license,
            ),
        ).fetchone()
        pg.commit()
    return dict(row)


def get_manifest(artifact_id: str) -> dict[str, Any] | None:
    with _pg() as pg:
        row = pg.execute(
            "SELECT * FROM publication.artifact_manifest WHERE artifact_id=%s", (artifact_id,)
        ).fetchone()
    return dict(row) if row else None


def list_manifests(*, owner_id: str = "", workspace_id: str = "", state: str = "", limit: int = 100) -> list[dict[str, Any]]:
    sql = "SELECT * FROM publication.artifact_manifest WHERE 1=1"
    args: list[Any] = []
    if owner_id:
        sql += " AND owner_id=%s"
        args.append(owner_id)
    if workspace_id:
        sql += " AND workspace_id=%s"
        args.append(workspace_id)
    if state:
        sql += " AND state=%s"
        args.append(state)
    sql += " ORDER BY created_at DESC LIMIT %s"
    args.append(max(1, min(limit, 500)))
    with _pg() as pg:
        return [dict(row) for row in pg.execute(sql, args).fetchall()]


def list_revisions(artifact_id: str) -> list[dict[str, Any]]:
    with _pg() as pg:
        rows = pg.execute(
            "SELECT artifact_id,revision,content_hash,size_bytes,media_type,created_by,note,created_at "
            "FROM publication.artifact_revisions WHERE artifact_id=%s ORDER BY revision",
            (artifact_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def add_revision(
    artifact_id: str, revision: int, content_hash: str, size_bytes: int,
    media_type: str, created_by: str, note: str = "",
) -> dict[str, Any]:
    from services.security.enforcement import require_service_authorization

    require_service_authorization("write")
    with _pg() as pg:
        row = pg.execute(
            "INSERT INTO publication.artifact_revisions "
            "(artifact_id,revision,content_hash,size_bytes,media_type,created_by,note) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (artifact_id, revision) DO NOTHING RETURNING *",
            (artifact_id, revision, content_hash, size_bytes, media_type, created_by, note),
        ).fetchone()
        pg.commit()
    return dict(row)


def append_event(artifact_id: str, action: str, actor: str, note: str = "") -> None:
    with _pg() as pg:
        row = pg.execute(
            "SELECT workspace_id FROM publication.artifact_manifest WHERE artifact_id=%s",
            (artifact_id,),
        ).fetchone()
        if row is None:
            raise ValueError("artifact not found")
        pg.execute(
            "INSERT INTO publication.artifact_manifest_events (event_id,artifact_id,action,actor,note) "
            "VALUES (%s,%s,%s,%s,%s)",
            ("aevt_" + uuid.uuid4().hex[:16], artifact_id, action, actor, note),
        )
        append_audit(pg, new_event(
            workspace_id=str(row["workspace_id"] or "ws_default"),
            aggregate_type="artifact", aggregate_id=artifact_id, action=action,
            result="succeeded", actor_id=actor, reason=note,
        ))
        pg.commit()


def list_events(artifact_id: str) -> list[dict[str, Any]]:
    with _pg() as pg:
        rows = pg.execute(
            "SELECT event_id,artifact_id,action,actor,note,created_at "
            "FROM publication.artifact_manifest_events WHERE artifact_id=%s "
            "ORDER BY created_at,event_id",
            (artifact_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_content_hash(artifact_id: str, content_hash: str) -> dict[str, Any]:
    with _pg() as pg:
        row = pg.execute(
            "UPDATE publication.artifact_manifest SET content_hash=%s,updated_at=now() "
            "WHERE artifact_id=%s RETURNING *",
            (content_hash, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.commit()
    return dict(row)


def set_storage_ref(artifact_id: str, storage_ref: str) -> dict[str, Any]:
    with _pg() as pg:
        row = pg.execute(
            "UPDATE publication.artifact_manifest SET storage_ref=%s,updated_at=now() "
            "WHERE artifact_id=%s RETURNING *",
            (storage_ref, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.commit()
    return dict(row)


def set_scope(artifact_id: str, scope: str, *, actor: str = "local") -> dict[str, Any]:
    from services.security.enforcement import require_service_authorization

    require_service_authorization("write")
    validate_scope(scope)
    with _pg() as pg:
        row = pg.execute(
            "UPDATE publication.artifact_manifest SET scope=%s,formalized_at=CASE WHEN %s='formal' THEN now() "
            "ELSE formalized_at END,formalized_by=CASE WHEN %s='formal' THEN %s ELSE formalized_by END,"
            "updated_at=now() WHERE artifact_id=%s RETURNING *",
            (scope, scope, scope, actor, artifact_id),
        ).fetchone()
        if not row:
            raise ValueError("artifact not found")
        pg.execute(
            "INSERT INTO publication.artifact_manifest_events (event_id,artifact_id,action,actor) "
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
    from services.security.enforcement import require_service_authorization

    require_service_authorization("write")
    validate(storage_mode, "accepted", "code")
    with _pg() as pg:
        existing = pg.execute(
            "SELECT * FROM publication.artifact_manifest WHERE artifact_id=%s FOR UPDATE", (artifact_id,)
        ).fetchone()
        if not existing:
            raise ValueError("artifact not found")
        if str(existing["scope"]) != "formal":
            raise ValueError("working artifact cannot be accepted; set scope=formal first")
        if str(existing["storage_mode"]) == "ephemeral" and storage_mode == "ephemeral":
            raise ValueError("ephemeral outputs cannot be accepted; move to private/classified")
        validate(storage_mode, "accepted", str(existing["artifact_class"]))
        claim_ids = list(source_claim_ids or [])
        if not claim_ids:
            raise ValueError("formal artifacts require at least one source claim")
        snapshots: dict[str, dict[str, Any]] = {}
        for claim_id in claim_ids:
            snapshot = get_claim_snapshot(claim_id)
            if snapshot:
                snapshots[claim_id] = snapshot.to_source()
        missing = sorted(set(claim_ids) - set(snapshots))
        if missing:
            raise ValueError(f"source claims not found: {missing}")
        working = [cid for cid, snap in snapshots.items() if str(snap.get("scope") or "") != "formal"]
        if working:
            raise ValueError(f"source claims are not formal: {sorted(working)}")
        not_accepted = [cid for cid, snap in snapshots.items() if str(snap.get("status") or "") != "accepted"]
        if not_accepted:
            raise ValueError(f"source claims are not accepted: {sorted(not_accepted)}")
        claim_hashes = {cid: str(snap.get("content_hash") or "") for cid, snap in snapshots.items()}
        row = pg.execute(
            "UPDATE publication.artifact_manifest SET storage_mode=%s,retention=%s,state='accepted',"
            "source_claim_ids=%s::jsonb,source_claim_hashes=%s::jsonb,source_claim_snapshots=%s::jsonb,"
            "updated_at=now() WHERE artifact_id=%s RETURNING *",
            (
                storage_mode, retention_for_mode(storage_mode),
                json.dumps(claim_ids), json.dumps(claim_hashes), json.dumps(snapshots), artifact_id,
            ),
        ).fetchone()
        pg.execute(
            "INSERT INTO publication.artifact_manifest_events (event_id,artifact_id,action,actor) "
            "VALUES (%s,%s,'promoted',%s)",
            ("aevt_" + uuid.uuid4().hex[:16], artifact_id, actor),
        )
        pg.commit()
    return dict(row)
