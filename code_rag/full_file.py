"""H5.1 read-only source snapshot and complete-file reader.

The reader is deterministic and never calls a model. It only returns a file
when the stored ``unit_type='file'`` unit matches the SHA-256 recorded in
``code_files``; snippets are never used as a full-file fallback.

An omitted ``snapshot_id`` selects the library's active snapshot. An explicit
snapshot id may be active or inactive so historical snapshots stay readable as
pinned edit bases.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from typing import Any

from code_rag.db import connection


class CodeFileError(ValueError):
    """Explicit snapshot/full-file failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _resolve_dsn(dsn: str | None) -> str:
    value = (
        dsn
        or os.environ.get("SCIPAL_CODE_READ_DSN", "").strip()
        or os.environ.get("SCIPAL_CODE_DSN", "").strip()
    )
    if not value:
        raise SystemExit("SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required")
    return value


def _value(row: dict[str, Any], key: str) -> str:
    return str(row.get(key) or "")


def _snapshot_row(
    conn: Any,
    library_id: str,
    snapshot_id: str = "",
) -> dict[str, Any]:
    columns = (
        "s.snapshot_id,s.source_id,s.library_id,s.commit_sha,s.ref,s.package_version,"
        "s.is_active,src.repo_url,src.license"
    )
    if snapshot_id:
        row = conn.execute(
            "SELECT "
            + columns
            + " FROM code_rag.code_snapshots s "
            "JOIN code_rag.code_sources src ON src.source_id=s.source_id "
            "WHERE s.library_id=%s AND s.snapshot_id=%s",
            (library_id, snapshot_id),
        ).fetchone()
        if not row:
            raise CodeFileError(
                "snapshot_not_found",
                f"snapshot not found for library {library_id}: {snapshot_id}",
            )
        return row
    row = conn.execute(
        "SELECT "
        + columns
        + " FROM code_rag.code_snapshots s "
        "JOIN code_rag.code_sources src ON src.source_id=s.source_id "
        "WHERE s.library_id=%s AND s.is_active "
        "ORDER BY s.created_at DESC LIMIT 1",
        (library_id,),
    ).fetchone()
    if not row:
        raise CodeFileError(
            "active_snapshot_not_found",
            f"no active snapshot for library {library_id}",
        )
    return row


def _snapshot_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": "code_snapshot",
        "library_id": _value(row, "library_id"),
        "snapshot_id": _value(row, "snapshot_id"),
        "source_id": _value(row, "source_id"),
        "commit_sha": _value(row, "commit_sha"),
        "ref": _value(row, "ref"),
        "package_version": _value(row, "package_version"),
        "is_active": bool(row.get("is_active")),
        "repo_url": _value(row, "repo_url"),
        "license": _value(row, "license"),
    }


def _full_file_payload(
    conn: Any,
    *,
    library_id: str,
    path: str,
    snapshot_row: dict[str, Any],
) -> dict[str, Any]:
    snapshot_id = _value(snapshot_row, "snapshot_id")
    file_row = conn.execute(
        "SELECT file_id,path,language,content_hash "
        "FROM code_rag.code_files "
        "WHERE library_id=%s AND snapshot_id=%s AND path=%s",
        (library_id, snapshot_id, path),
    ).fetchone()
    if not file_row:
        raise CodeFileError(
            "file_not_found",
            f"file not found in snapshot {snapshot_id}: {path}",
        )
    file_id = _value(file_row, "file_id")
    rows = conn.execute(
        "SELECT unit_id,unit_type,text,start_line,end_line "
        "FROM code_rag.code_units "
        "WHERE library_id=%s AND snapshot_id=%s AND file_id=%s AND unit_type='file' "
        "ORDER BY unit_id LIMIT 2",
        (library_id, snapshot_id, file_id),
    ).fetchall()
    if not rows:
        raise CodeFileError(
            "full_file_missing",
            f"no full-file unit for {path}; refusing to substitute a snippet",
        )
    if len(rows) > 1:
        raise CodeFileError(
            "full_file_ambiguous",
            f"multiple full-file units for {path}",
        )
    unit = rows[0]
    text = unit.get("text")
    if not isinstance(text, str):
        raise CodeFileError(
            "full_file_not_text",
            f"full-file unit is not text for {path}",
        )
    stored_hash = _value(file_row, "content_hash").strip().lower()
    computed_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if not stored_hash:
        raise CodeFileError(
            "content_hash_missing",
            f"full-file content hash is missing for {path}",
        )
    if stored_hash != computed_hash:
        raise CodeFileError(
            "content_hash_mismatch",
            f"full-file content hash mismatch for {path}: "
            f"stored={stored_hash} computed={computed_hash}",
        )
    payload = _snapshot_payload(snapshot_row)
    payload.update(
        {
            "kind": "code_full_file",
            "path": path,
            "language": _value(file_row, "language"),
            "file_id": file_id,
            "unit_id": _value(unit, "unit_id"),
            "unit_type": "file",
            "full_file": True,
            "content_hash": stored_hash,
            "computed_content_hash": computed_hash,
            "hash_verified": True,
            "byte_length": len(text.encode("utf-8")),
            "line_count": text.count("\n") + 1,
            "text": text,
        }
    )
    return payload


def get_snapshot(
    library_id: str,
    *,
    snapshot_id: str | None = None,
    dsn: str | None = None,
) -> dict[str, Any]:
    """Return source/snapshot binding metadata.

    Without ``snapshot_id`` the library's active snapshot is required. With an
    explicit id, an inactive pinned snapshot remains readable.
    """
    library = str(library_id or "")
    if not library:
        raise ValueError("library_id is required")
    with connection(_resolve_dsn(dsn)) as conn:
        row = _snapshot_row(conn, library, str(snapshot_id or ""))
    return _snapshot_payload(row)


def get_full_file(
    library_id: str,
    path: str,
    *,
    snapshot_id: str | None = None,
    dsn: str | None = None,
) -> dict[str, Any]:
    """Return the hash-verified complete file for a pinned source snapshot."""
    library = str(library_id or "")
    file_path = str(path or "")
    if not library:
        raise ValueError("library_id is required")
    if not file_path:
        raise ValueError("path is required")
    with connection(_resolve_dsn(dsn)) as conn:
        snapshot_row = _snapshot_row(conn, library, str(snapshot_id or ""))
        return _full_file_payload(
            conn,
            library_id=library,
            path=file_path,
            snapshot_row=snapshot_row,
        )


def get_file_for_unit(
    library_id: str,
    unit_id: str,
    *,
    snapshot_id: str | None = None,
    dsn: str | None = None,
) -> dict[str, Any]:
    """Resolve a symbol/unit to its complete source file and snapshot binding."""
    library = str(library_id or "")
    target_unit = str(unit_id or "")
    if not library:
        raise ValueError("library_id is required")
    if not target_unit:
        raise ValueError("unit_id is required")
    with connection(_resolve_dsn(dsn)) as conn:
        unit_row = conn.execute(
            "SELECT u.unit_id,u.symbol_name,u.unit_type,u.snapshot_id,u.start_line,"
            "u.end_line,u.file_id,u.library_id,f.path,"
            "f.snapshot_id AS file_snapshot_id,f.library_id AS file_library_id "
            "FROM code_rag.code_units u "
            "JOIN code_rag.code_files f ON f.file_id=u.file_id "
            "WHERE u.unit_id=%s AND u.library_id=%s",
            (target_unit, library),
        ).fetchone()
        if not unit_row:
            raise CodeFileError(
                "unit_not_found",
                f"unit not found for library {library}: {target_unit}",
            )
        unit_snapshot_id = _value(unit_row, "snapshot_id")
        expected_snapshot = str(snapshot_id or "")
        if expected_snapshot and expected_snapshot != unit_snapshot_id:
            raise CodeFileError(
                "unit_snapshot_mismatch",
                f"unit {target_unit} belongs to snapshot {unit_snapshot_id}, "
                f"not {expected_snapshot}",
            )
        if (
            _value(unit_row, "file_snapshot_id") != unit_snapshot_id
            or _value(unit_row, "file_library_id") != _value(unit_row, "library_id")
        ):
            raise CodeFileError(
                "unit_file_binding_mismatch",
                f"unit {target_unit} and its file disagree on library/snapshot",
            )
        snapshot_row = _snapshot_row(conn, library, unit_snapshot_id)
        result = _full_file_payload(
            conn,
            library_id=library,
            path=_value(unit_row, "path"),
            snapshot_row=snapshot_row,
        )
    result["requested_unit"] = {
        "unit_id": _value(unit_row, "unit_id"),
        "unit_type": _value(unit_row, "unit_type"),
        "symbol_name": _value(unit_row, "symbol_name"),
        "start_line": int(unit_row.get("start_line") or 0),
        "end_line": int(unit_row.get("end_line") or 0),
    }
    return result


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--library-id", required=True)
    parser.add_argument("--snapshot-id", default="")
    parser.add_argument("--dsn", default="")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read CodeRAG full files or snapshots")
    sub = parser.add_subparsers(dest="command", required=True)
    snapshot = sub.add_parser("snapshot", help="read snapshot/source binding")
    _add_common(snapshot)
    file_parser = sub.add_parser("file", help="read a hash-verified full file")
    _add_common(file_parser)
    file_parser.add_argument("--path", required=True)
    unit_parser = sub.add_parser("unit", help="resolve a unit to its full file")
    _add_common(unit_parser)
    unit_parser.add_argument("--unit-id", required=True)
    args = parser.parse_args()
    try:
        if args.command == "snapshot":
            result = get_snapshot(
                args.library_id,
                snapshot_id=args.snapshot_id or None,
                dsn=args.dsn or None,
            )
        elif args.command == "file":
            result = get_full_file(
                args.library_id,
                args.path,
                snapshot_id=args.snapshot_id or None,
                dsn=args.dsn or None,
            )
        else:
            result = get_file_for_unit(
                args.library_id,
                args.unit_id,
                snapshot_id=args.snapshot_id or None,
                dsn=args.dsn or None,
            )
    except CodeFileError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
