"""S7-A single-user hypothesis registry. No auto judgment, no candidate search."""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from services.db.pg_pool import core_connection

RELATIONS = {"supports", "opposes", "neutral"}
ASSESSMENT_STATUS = {
    "working_supported",
    "working_refuted",
    "working_inconclusive",
    "parked",
}


def content_hash(statement: str, rationale: str = "") -> str:
    return hashlib.sha256(f"{statement}\n{rationale}".encode("utf-8")).hexdigest()


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:16]


def _event(pg, hypothesis_id: str, action: str, actor: str, note: str = "") -> None:
    pg.execute(
        "INSERT INTO hypothesis_events (event_id,hypothesis_id,action,actor,note) VALUES (%s,%s,%s,%s,%s)",
        (_id("hevt_"), hypothesis_id, action, actor, note),
    )


def create_hypothesis(
    title: str,
    statement: str,
    *,
    owner_id: str = "local",
    rationale: str = "",
    workspace_id: str = "ws_default",
) -> dict[str, Any]:
    if not title.strip() or not statement.strip():
        raise ValueError("title and statement are required")
    hypothesis_id = _id("hyp_")
    version_id = _id("hver_")
    digest = content_hash(statement, rationale)
    with core_connection() as pg:
        pg.execute(
            "INSERT INTO hypotheses (hypothesis_id,workspace_id,owner_id,title,current_version) "
            "VALUES (%s,%s,%s,%s,1)",
            (hypothesis_id, workspace_id, owner_id, title.strip()),
        )
        pg.execute(
            "INSERT INTO hypothesis_versions (version_id,hypothesis_id,version,statement,rationale,content_hash,created_by) "
            "VALUES (%s,%s,1,%s,%s,%s,%s)",
            (version_id, hypothesis_id, statement.strip(), rationale, digest, owner_id),
        )
        _event(pg, hypothesis_id, "created", owner_id, title.strip())
        pg.commit()
    return get_hypothesis(hypothesis_id) or {}


def add_version(
    hypothesis_id: str,
    statement: str,
    *,
    rationale: str = "",
    actor: str = "local",
) -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "SELECT current_version FROM hypotheses WHERE hypothesis_id=%s FOR UPDATE", (hypothesis_id,)
        ).fetchone()
        if not row:
            raise ValueError("hypothesis not found")
        version = int(row["current_version"]) + 1
        pg.execute(
            "INSERT INTO hypothesis_versions (version_id,hypothesis_id,version,statement,rationale,content_hash,created_by) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (_id("hver_"), hypothesis_id, version, statement.strip(), rationale, content_hash(statement, rationale), actor),
        )
        pg.execute(
            "UPDATE hypotheses SET current_version=%s, updated_at=now() WHERE hypothesis_id=%s",
            (version, hypothesis_id),
        )
        _event(pg, hypothesis_id, f"version:{version}", actor)
        pg.commit()
    return get_hypothesis(hypothesis_id) or {}


def attach_claim(
    hypothesis_id: str,
    claim_id: str,
    relation: str = "supports",
    *,
    note: str = "",
    actor: str = "local",
) -> dict[str, Any]:
    if relation not in RELATIONS:
        raise ValueError("relation must be supports/opposes/neutral")
    with core_connection() as pg:
        if not pg.execute("SELECT 1 FROM claims.claim_cards WHERE claim_id=%s", (claim_id,)).fetchone():
            raise ValueError("claim not found")
        version_row = pg.execute(
            "SELECT current_version FROM hypotheses WHERE hypothesis_id=%s", (hypothesis_id,)
        ).fetchone()
        based_on_version = int(version_row["current_version"]) if version_row else None
        pg.execute(
            "INSERT INTO hypothesis_claims (hypothesis_id,claim_id,relation,added_by,note,based_on_version) "
            "VALUES (%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (hypothesis_id,claim_id) DO UPDATE SET relation=EXCLUDED.relation, "
            "note=EXCLUDED.note, based_on_version=EXCLUDED.based_on_version",
            (hypothesis_id, claim_id, relation, actor, note, based_on_version),
        )
        _event(pg, hypothesis_id, f"claim:{relation}", actor, claim_id)
        pg.commit()
    return get_hypothesis(hypothesis_id) or {}


def assess(
    hypothesis_id: str,
    status: str,
    *,
    rationale: str = "",
    assessor_id: str = "local",
) -> dict[str, Any]:
    if status not in ASSESSMENT_STATUS:
        raise ValueError("unsupported assessment status")
    with core_connection() as pg:
        row = pg.execute(
            "SELECT current_version FROM hypotheses WHERE hypothesis_id=%s", (hypothesis_id,)
        ).fetchone()
        if not row:
            raise ValueError("hypothesis not found")
        assessment_id = _id("hasm_")
        pg.execute(
            "INSERT INTO hypothesis_assessments "
            "(assessment_id,hypothesis_id,assessor_id,scope,status,rationale,based_on_version) "
            "VALUES (%s,%s,%s,'personal',%s,%s,%s)",
            (assessment_id, hypothesis_id, assessor_id, status, rationale, int(row["current_version"])),
        )
        _event(pg, hypothesis_id, f"assessment:{status}", assessor_id, rationale)
        pg.commit()
    return get_hypothesis(hypothesis_id) or {}


def archive(hypothesis_id: str, *, actor: str = "local") -> dict[str, Any]:
    with core_connection() as pg:
        pg.execute(
            "UPDATE hypotheses SET lifecycle_status='archived', updated_at=now() WHERE hypothesis_id=%s",
            (hypothesis_id,),
        )
        _event(pg, hypothesis_id, "archived", actor)
        pg.commit()
    return get_hypothesis(hypothesis_id) or {}


def get_hypothesis(hypothesis_id: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute("SELECT * FROM hypotheses WHERE hypothesis_id=%s", (hypothesis_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result["versions"] = [
            dict(item)
            for item in pg.execute(
                "SELECT * FROM hypothesis_versions WHERE hypothesis_id=%s ORDER BY version", (hypothesis_id,)
            ).fetchall()
        ]
        result["claims"] = [
            dict(item)
            for item in pg.execute(
                "SELECT * FROM hypothesis_claims WHERE hypothesis_id=%s ORDER BY added_at", (hypothesis_id,)
            ).fetchall()
        ]
        result["assessments"] = [
            dict(item)
            for item in pg.execute(
                "SELECT * FROM hypothesis_assessments WHERE hypothesis_id=%s ORDER BY created_at DESC",
                (hypothesis_id,),
            ).fetchall()
        ]
        return result


def list_hypotheses(limit: int = 50) -> list[dict[str, Any]]:
    with core_connection() as pg:
        return [
            dict(row)
            for row in pg.execute(
                "SELECT * FROM hypotheses ORDER BY updated_at DESC LIMIT %s", (max(1, min(limit, 200)),)
            ).fetchall()
        ]
