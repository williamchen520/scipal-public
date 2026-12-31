"""Import session persistence (single tenant)."""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import hashlib
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from services.db.pg_pool import core_connection
from services.imports.detector import detect
from services.imports.router import route
from services.imports.libraries import resolve_library_id
from services.imports.staging import tenant_staging_root
from services.security.path_guard import PathGuardError, resolve_within


# Workspace ids (ws_default, ws_1) are accepted as the tenant boundary so an
# import session can be bound to the caller's principal workspace.
TENANT_RE = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class ImportSessionError(ValueError):
    """Invalid import request."""


def _validate_tenant(value: str) -> str:
    tenant = str(value or "").strip().lower()
    if not TENANT_RE.fullmatch(tenant):
        raise ImportSessionError("invalid tenant_id")
    return tenant


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def _staging_root(tenant_id: str) -> Path:
    return tenant_staging_root(_validate_tenant(tenant_id))


def resolve_staged_path(
    tenant_id: str,
    value: str | Path,
    *,
    allow_absolute: bool = False,
) -> Path:
    """Resolve an import path inside this tenant's controlled staging root.

    Client payloads may only use relative paths without ``..`` components.
    Symlinks are followed by ``resolve()`` and rejected when they escape.
    """
    text = str(value or "").strip()
    if not text:
        raise ImportSessionError("import path is required")
    if "\x00" in text:
        raise ImportSessionError("import path contains NUL")
    raw = Path(text)
    if ".." in raw.parts:
        raise ImportSessionError("path traversal is not allowed")
    if raw.is_absolute() and not allow_absolute:
        raise ImportSessionError("absolute paths are not allowed")
    try:
        resolved = resolve_within(
            _staging_root(tenant_id), raw, allow_absolute=allow_absolute,
        )
    except PathGuardError as exc:
        raise ImportSessionError(str(exc)) from exc
    if not resolved.exists():
        raise ImportSessionError("staged path not found")
    return resolved


def _content_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_item_paths(tenant_id: str, item: dict[str, Any]) -> None:
    """Re-check stored paths when an import is processed later."""
    for field in ("staged_path", "fallback_path"):
        value = str(item.get(field) or "").strip()
        if value:
            resolve_staged_path(tenant_id, value, allow_absolute=True)


def create_import(
    *,
    tenant_id: str,
    library_id: str,
    origin: str,
    items: Iterable[dict[str, Any]],
    created_by: str = "",
    allow_absolute_paths: bool = False,
) -> dict[str, Any]:
    require_service_authorization("write")
    rows = list(items)
    if not rows:
        raise ImportSessionError("at least one item is required")
    if len(rows) > 1000:
        raise ImportSessionError("at most 1000 items per import session")
    if origin not in {"manual", "dsh", "api", "online"}:
        raise ImportSessionError(f"invalid origin: {origin}")
    if library_id:
        library_id = resolve_library_id(library_id)
    tenant_id = _validate_tenant(tenant_id)
    if not library_id:
        raise ImportSessionError("tenant_id and library_id are required")

    import_id = _new_id("imp")
    prepared = []
    for index, item in enumerate(rows, start=1):
        if not isinstance(item, dict):
            raise ImportSessionError(f"item {index} must be an object")
        uri = str(item.get("uri") or "").strip()
        staged = ""
        if str(item.get("staged_path") or "").strip():
            staged = str(
                resolve_staged_path(
                    tenant_id,
                    str(item.get("staged_path") or ""),
                    allow_absolute=allow_absolute_paths,
                )
            )
        fallback = ""
        if str(item.get("fallback_path") or "").strip():
            fallback = str(
                resolve_staged_path(
                    tenant_id,
                    str(item.get("fallback_path") or ""),
                    allow_absolute=allow_absolute_paths,
                )
            )
        content_hash = str(item.get("content_hash") or "").strip().lower()
        if content_hash and not SHA256_RE.fullmatch(content_hash):
            raise ImportSessionError("content_hash must be a sha256 hex digest")
        if staged and Path(staged).is_file():
            actual = _content_hash(Path(staged))
            if content_hash and content_hash != actual:
                raise ImportSessionError("content_hash does not match staged file")
            content_hash = actual
        detection = detect(staged or uri)
        routed = route(detection.source_kind)
        status = "quarantined" if routed.lane == "quarantine" else "detected"
        prepared.append(
            {
                "item_id": f"item_{index:04d}",
                "kind": detection.kind,
                "source_kind": detection.source_kind,
                "source_uri": uri,
                "staged_path": staged,
                "fallback_path": fallback,
                "content_hash": content_hash,
                "paper_id_override": str(item.get("paper_id_override") or ""),
                "status": status,
                "error": "" if status == "detected" else "format not recognized",
            }
        )

    with core_connection() as pg:
        pg.execute(
            "INSERT INTO import_sessions "
            "(import_id,tenant_id,library_id,origin,status,total_items,created_by) "
            "VALUES (%s,%s,%s,%s,'queued',%s,%s)",
            (import_id, tenant_id, library_id, origin, len(prepared), created_by),
        )
        for row in prepared:
            pg.execute(
                "INSERT INTO import_items "
                "(import_id,item_id,kind,source_kind,source_uri,staged_path,fallback_path,content_hash,paper_id_override,status,error) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    import_id,
                    row["item_id"],
                    row["kind"],
                    row["source_kind"],
                    row["source_uri"],
                    row["staged_path"],
                    row["fallback_path"],
                    row["content_hash"],
                    row["paper_id_override"],
                    row["status"],
                    row["error"],
                ),
            )
    return get_import(import_id)


_STAGES = {
    "received": "received",
    "detected": "detected",
    "routed": "routing",
    "parsed": "parsed",
    "built": "built",
    "indexed": "indexed",
    "draft": "draft",
    "needs_review": "needs_review",
    "quarantined": "quarantined",
    "failed": "failed",
}


def stage_for(status: str) -> str:
    return _STAGES.get(status, "unknown")


def error_code_for(error: str) -> str:
    value = (error or "").lower()
    if not value:
        return ""
    if "abstract too short" in value:
        return "abstract_too_short"
    if "no paragraphs" in value:
        return "empty_document"
    if "file not found" in value:
        return "file_not_found"
    if "unsupported" in value or "format not recognized" in value:
        return "unsupported_format"
    if "parse" in value or "parser" in value:
        return "parse_error"
    return "import_error"


_METADATA_FIELDS = {"doi", "year", "title", "journal", "abstract"}


def apply_metadata_fields(
    parsed: dict[str, Any] | None, fields: dict[str, Any], *, actor: str
) -> dict[str, Any]:
    """Validate and merge review metadata; keep a compact audit trail."""
    payload = dict(parsed or {})
    clean: dict[str, Any] = {}
    for key, value in (fields or {}).items():
        if key not in _METADATA_FIELDS:
            raise ImportSessionError(f"unsupported metadata field: {key}")
        if key == "year":
            try:
                year = int(value)
            except (TypeError, ValueError):
                raise ImportSessionError("year must be an integer") from None
            if not 1900 <= year <= 2100:
                raise ImportSessionError("year out of range")
            clean[key] = year
        else:
            text = str(value or "").strip()
            if key in {"doi", "title"} and not text:
                raise ImportSessionError(f"{key} cannot be empty")
            clean[key] = text
    if not clean:
        raise ImportSessionError("no metadata fields")
    before = {}
    after = {}
    for key, value in clean.items():
        old = payload.get(key)
        if old != value:
            before[key] = old
            after[key] = (f"<{len(value)} chars>" if key == "abstract" else value)
    payload.update(clean)
    history = list(payload.get("metadata_audit") or [])
    history.append(
        {
            "by": actor or "unknown",
            "at": datetime.now(timezone.utc).isoformat(),
            "fields": sorted(clean),
            "before": before,
            "after": after,
        }
    )
    payload["metadata_audit"] = history[-20:]
    return payload


def update_item_metadata(
    import_id: str, item_id: str, fields: dict[str, Any], *, actor: str = ""
) -> dict[str, Any]:
    require_service_authorization("write")
    with core_connection() as pg:
        row = pg.execute(
            "SELECT parsed_json FROM import_items WHERE import_id=%s AND item_id=%s",
            (import_id, item_id),
        ).fetchone()
        if not row:
            raise ImportSessionError(f"item not found: {item_id}")
        payload = apply_metadata_fields(row["parsed_json"], fields, actor=actor)
        import json

        pg.execute(
            "UPDATE import_items SET parsed_json=%s::jsonb,status='detected',"
            "error=NULL,updated_at=now() WHERE import_id=%s AND item_id=%s",
            (json.dumps(payload, ensure_ascii=False), import_id, item_id),
        )
    result = get_import(import_id)
    from services.imports import tracking

    tracking.sync_created(result)
    return result


def get_import(import_id: str) -> dict[str, Any]:
    with core_connection() as pg:
        session = pg.execute(
            "SELECT * FROM import_sessions WHERE import_id=%s", (import_id,)
        ).fetchone()
        if not session:
            raise ImportSessionError(f"import not found: {import_id}")
        items = pg.execute(
            "SELECT * FROM import_items WHERE import_id=%s ORDER BY item_id",
            (import_id,),
        ).fetchall()
    result = dict(session)
    result["items"] = []
    for item in items:
        value = dict(item)
        value["tenant_id"] = result["tenant_id"]
        value["library_id"] = result["library_id"]
        value["stage"] = stage_for(str(value.get("status") or ""))
        value["error_code"] = error_code_for(str(value.get("error") or ""))
        result["items"].append(value)
    return result


def list_items(import_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT * FROM import_items WHERE import_id=%s ORDER BY item_id",
            (import_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def retry_items(import_id: str) -> dict[str, Any]:
    require_service_authorization("write")
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT item_id,source_kind FROM import_items "
            "WHERE import_id=%s AND status IN ('failed','quarantined','needs_review')",
            (import_id,),
        ).fetchall()
        for row in rows:
            routed = route(row["source_kind"])
            if routed.lane == "quarantine":
                continue
            pg.execute(
                "UPDATE import_items SET status='detected', error=NULL, updated_at=now() "
                "WHERE import_id=%s AND item_id=%s",
                (import_id, row["item_id"]),
            )
        pg.execute(
            "UPDATE import_sessions SET status='queued', updated_at=now() WHERE import_id=%s",
            (import_id,),
        )
    return get_import(import_id)


def set_item_status(import_id: str, item_id: str, status: str, error: str = "") -> None:
    require_service_authorization("write")
    allowed = {
        "received",
        "detected",
        "routed",
        "parsed",
        "built",
        "indexed",
        "draft",
        "failed",
        "needs_review",
        "quarantined",
    }
    if status not in allowed:
        raise ImportSessionError(f"invalid item status: {status}")
    with core_connection() as pg:
        pg.execute(
            "UPDATE import_items SET status=%s,error=%s,updated_at=now() "
            "WHERE import_id=%s AND item_id=%s",
            (status, error or None, import_id, item_id),
        )


def finalize_session(
    import_id: str, *, processed: int, failed: int, status: str
) -> None:
    require_service_authorization("write")
    if status not in {"queued", "running", "review", "completed", "partial", "failed"}:
        raise ImportSessionError(f"invalid session status: {status}")
    with core_connection() as pg:
        pg.execute(
            "UPDATE import_sessions SET status=%s,processed_items=%s,failed_items=%s,"
            "updated_at=now() WHERE import_id=%s",
            (status, processed, failed, import_id),
        )


def set_item_parsed(import_id: str, item_id: str, payload: dict[str, Any]) -> None:
    require_service_authorization("write")
    import json

    with core_connection() as pg:
        pg.execute(
            "UPDATE import_items SET parsed_json=%s::jsonb,status='parsed',updated_at=now() "
            "WHERE import_id=%s AND item_id=%s",
            (json.dumps(payload, ensure_ascii=False), import_id, item_id),
        )


def created_by_for(import_id: str) -> str:
    with core_connection() as pg:
        row = pg.execute(
            "SELECT created_by FROM import_sessions WHERE import_id = %s",
            (import_id,),
        ).fetchone()
    return str(row[0] or "") if row else ""
