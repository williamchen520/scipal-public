"""Independent artifact payload store (scipal_artifacts).

No cross-database foreign keys. The manifest in scipal_core points here with
storage_ref=artifact://<artifact_id>.
"""
from __future__ import annotations

import hashlib
import os
from typing import Any

from services.db.pg_pool import pg_connection


def dsn() -> str:
    return (
        os.environ.get("SCIPAL_ARTIFACTS_DSN", "").strip()
        or os.environ.get("SCIPAL_ARTIFACTS_READER_DSN", "").strip()
    )


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def replace(artifact_id: str, content: bytes | str, media_type: str = "application/octet-stream") -> dict[str, Any]:
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = sha256(data)
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with pg_connection(conn_dsn) as pg:
        pg.execute(
            "INSERT INTO artifact_payloads (artifact_id,content,media_type,size_bytes,sha256) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (artifact_id) DO UPDATE SET "
            "content=EXCLUDED.content,media_type=EXCLUDED.media_type,"
            "size_bytes=EXCLUDED.size_bytes,sha256=EXCLUDED.sha256,created_at=now()",
            (artifact_id, data, media_type, len(data), digest),
        )
        pg.commit()
    return {"artifact_id": artifact_id, "sha256": digest, "size_bytes": len(data), "media_type": media_type}


def put(artifact_id: str, content: bytes | str, media_type: str = "application/octet-stream") -> dict[str, Any]:
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = sha256(data)
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with pg_connection(conn_dsn) as pg:
        row = pg.execute(
            "INSERT INTO artifact_payloads (artifact_id,content,media_type,size_bytes,sha256) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (artifact_id) DO NOTHING RETURNING *",
            (artifact_id, data, media_type, len(data), digest),
        ).fetchone()
        if not row:
            existing = pg.execute(
                "SELECT artifact_id,sha256,size_bytes,media_type FROM artifact_payloads WHERE artifact_id=%s",
                (artifact_id,),
            ).fetchone()
            if not existing or existing["sha256"] != digest:
                raise ValueError("artifact payload already exists with a different hash")
            row = existing
        pg.commit()
    return {"artifact_id": artifact_id, "sha256": digest, "size_bytes": len(data), "media_type": media_type}


def put_revision(artifact_id: str, revision: int, content: bytes | str, media_type: str = "application/octet-stream") -> dict[str, Any]:
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = sha256(data)
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with pg_connection(conn_dsn) as pg:
        pg.execute(
            "INSERT INTO artifact_payload_revisions (artifact_id,revision,content,sha256) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT (artifact_id,revision) DO NOTHING",
            (artifact_id, revision, data, digest),
        )
        pg.commit()
    return {"artifact_id": artifact_id, "revision": revision, "sha256": digest, "size_bytes": len(data), "media_type": media_type}


def get_revision(artifact_id: str, revision: int) -> dict[str, Any] | None:
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with pg_connection(conn_dsn) as pg:
        row = pg.execute(
            "SELECT artifact_id,revision,content,sha256 FROM artifact_payload_revisions "
            "WHERE artifact_id=%s AND revision=%s",
            (artifact_id, revision),
        ).fetchone()
    if not row:
        return None
    return {"artifact_id": row["artifact_id"], "revision": row["revision"], "content": bytes(row["content"]), "sha256": row["sha256"]}


def get(artifact_id: str) -> dict[str, Any] | None:
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with pg_connection(conn_dsn) as pg:
        row = pg.execute(
            "SELECT artifact_id,content,media_type,size_bytes,sha256,created_at "
            "FROM artifact_payloads WHERE artifact_id=%s",
            (artifact_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "artifact_id": row["artifact_id"], "content": bytes(row["content"]), "media_type": row["media_type"],
        "size_bytes": row["size_bytes"], "sha256": row["sha256"], "created_at": row["created_at"],
    }
