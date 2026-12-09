"""Draft staging and immutable proposal submission."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from psycopg.rows import dict_row

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.evidence.ref import EvidenceRef


def canonical_tree_hash(tree: dict[str, Any]) -> str:
    raw = json.dumps(tree, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_evidence_tree(tree: Any) -> dict[str, Any]:
    EvidenceRef.from_tree(tree)
    return tree


def _insert_draft(conn, *, claim_id: str, title: str, claim_text: str, claim_type: str, evidence_root_id: str, evidence_tree: dict, origin: str, root_proposal_id: str | None, parent_proposal_id: str | None, actor: str, workspace_id: str) -> dict:
    draft_id = uuid4()
    tree = validate_evidence_tree(evidence_tree)
    tree_hash = canonical_tree_hash(tree)
    conn.execute(
        """INSERT INTO proposal_drafts
           (draft_id, workspace_id, claim_id, root_proposal_id, parent_proposal_id,
            origin, title, claim_text, claim_type, evidence_root_id, evidence_tree,
            evidence_hash, evidence_source_kind, created_by)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)""",
        (draft_id, workspace_id, claim_id, root_proposal_id, parent_proposal_id, origin, title, claim_text, claim_type,
         evidence_root_id, json.dumps(tree), tree_hash, tree["source_kind"], actor),
    )
    return {"draft_id": str(draft_id), "state": "editing", "evidence_hash": tree_hash}


def create_draft(*, claim_id: str, title: str, claim_text: str, claim_type: str, evidence_root_id: str, evidence_tree: dict, origin: str = "initial", root_proposal_id: str | None = None, parent_proposal_id: str | None = None, actor: str = "human", workspace_id: str = "ws_default", conn=None) -> dict:
    if not str(claim_id).strip() or not str(title).strip() or not str(claim_text).strip():
        raise ValueError("claim_id, title, claim_text are required")
    if origin not in {"initial", "manual_revision", "regeneration"}:
        raise ValueError("invalid origin")
    owns = conn is None
    if owns:
        conn = core_connection()
    conn.row_factory = dict_row
    try:
        set_search_path(conn, "claims")
        result = _insert_draft(conn, claim_id=claim_id, title=title, claim_text=claim_text, claim_type=claim_type, evidence_root_id=evidence_root_id, evidence_tree=evidence_tree, origin=origin, root_proposal_id=root_proposal_id, parent_proposal_id=parent_proposal_id, actor=actor, workspace_id=workspace_id)
        if owns:
            conn.commit()
        return result
    finally:
        if owns:
            conn.close()


def submit_draft(draft_id: str, *, actor: str = "human", conn=None) -> dict:
    owns = conn is None
    if owns:
        conn = core_connection()
        conn.row_factory = dict_row
    try:
        set_search_path(conn, "claims")
        row = conn.execute("SELECT * FROM proposal_drafts WHERE draft_id=%s FOR UPDATE", (draft_id,)).fetchone()
        if not row:
            raise ValueError("draft not found")
        draft = dict(row)
        if draft["state"] == "submitted" and draft.get("submitted_proposal_id"):
            proposal = conn.execute("SELECT * FROM claim_proposals WHERE proposal_id=%s", (draft["submitted_proposal_id"],)).fetchone()
            return {"proposal": dict(proposal), "replayed": True}
        if draft["state"] != "editing":
            raise ValueError("draft is not editable")
        tree = validate_evidence_tree(draft["evidence_tree"])
        workspace_id = str(draft.get("workspace_id") or "ws_default")
        proposal_id = uuid4()
        root = draft.get("root_proposal_id") or proposal_id
        parent = draft.get("parent_proposal_id")
        if parent:
            parent_row = conn.execute("SELECT state FROM claim_proposals WHERE proposal_id=%s", (parent,)).fetchone()
            if not parent_row:
                raise ValueError("parent proposal not found")
        version = 1
        if parent or draft.get("root_proposal_id"):
            version = int(conn.execute("SELECT COALESCE(MAX(version_no),0)+1 FROM claim_proposals WHERE root_proposal_id=%s", (root,)).fetchone()[0])
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO claim_proposals
               (proposal_id, source_draft_id, workspace_id, claim_id, root_proposal_id, parent_proposal_id,
                version_no, origin, state, state_version, title, claim_text, claim_type, evidence_root_id,
                evidence_tree, evidence_hash, evidence_source_kind, created_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'pending_review',0,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)""",
            (proposal_id, draft_id, workspace_id, draft["claim_id"], root, parent, version, draft["origin"], draft["title"],
             draft["claim_text"], draft["claim_type"], draft["evidence_root_id"], json.dumps(tree),
             draft["evidence_hash"], tree["source_kind"], actor),
        )
        anchor = tree["anchor"]
        conn.execute(
            """INSERT INTO proposal_evidence
               (evidence_id, proposal_id, workspace_id, root_node_id, source_kind, document_id,
                document_version, section_path, anchor, source_marker, tree_json, tree_hash)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s)""",
            (uuid4(), proposal_id, workspace_id, draft["evidence_root_id"], tree["source_kind"], tree["document_id"],
             tree.get("document_version"), json.dumps(tree.get("section_path") or []), json.dumps(anchor),
             json.dumps(tree.get("source_marker") or {}), json.dumps(tree), draft["evidence_hash"]),
        )
        conn.execute("UPDATE proposal_drafts SET state='submitted', submitted_proposal_id=%s, updated_at=now() WHERE draft_id=%s", (proposal_id, draft_id))
        conn.execute(
            """INSERT INTO proposal_audit
               (audit_id, workspace_id, proposal_id, parent_proposal_id, evidence_root_id, action, result,
                from_state, to_state, reason, actor_id, created_at)
               VALUES (%s,%s,%s,%s,%s,'submit','succeeded','draft','pending_review','',%s,%s)""",
            (uuid4(), workspace_id, proposal_id, parent, draft["evidence_root_id"], actor, now),
        )
        if owns:
            conn.commit()
        proposal = conn.execute("SELECT * FROM claim_proposals WHERE proposal_id=%s", (proposal_id,)).fetchone()
        return {"proposal": dict(proposal), "replayed": False}
    finally:
        if owns:
            conn.close()
