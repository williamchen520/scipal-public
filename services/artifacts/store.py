"""Independent artifact payload store (scipal_artifacts).

No cross-database foreign keys. The manifest in scipal_core points here with
storage_ref=artifact://<artifact_id>.
"""
from __future__ import annotations

import hashlib
import os
from typing import Any

import psycopg


def dsn() -> str:
    return (
        os.environ.get("SCIPAL_ARTIFACTS_DSN", "").strip()
        or os.environ.get("SCIPAL_ARTIFACTS_READER_DSN", "").strip()
    )


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def put(artifact_id: str, content: bytes | str, media_type: str = "application/octet-stream") -> dict[str, Any]:
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = sha256(data)
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with psycopg.connect(conn_dsn) as pg:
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
            if not existing or existing[1] != digest:
                raise ValueError("artifact payload already exists with a different hash")
            row = existing
        pg.commit()
    return {"artifact_id": artifact_id, "sha256": digest, "size_bytes": len(data), "media_type": media_type}


def get(artifact_id: str) -> dict[str, Any] | None:
    conn_dsn = dsn()
    if not conn_dsn:
        raise RuntimeError("SCIPAL_ARTIFACTS_DSN is not configured")
    with psycopg.connect(conn_dsn) as pg:
        row = pg.execute(
            "SELECT artifact_id,content,media_type,size_bytes,sha256,created_at "
            "FROM artifact_payloads WHERE artifact_id=%s",
            (artifact_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "artifact_id": row[0], "content": bytes(row[1]), "media_type": row[2],
        "size_bytes": row[3], "sha256": row[4], "created_at": row[5],
    }
