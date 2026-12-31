"""Independent code-rag HTTP service (P5 UI backend).

Run separately from SciPal:
    python -m code_rag.api --port 5010
"""

from __future__ import annotations

import argparse
import hmac
import json
import logging
import os
import time

from code_rag.db import connection
from flask import Flask, g, jsonify, request

from code_rag.authz import authorize_library
from code_rag.context import build_context
from code_rag.full_file import (
    CodeFileError,
    get_file_for_unit,
    get_full_file,
    get_snapshot,
)
from code_rag.query import parse_query
from code_rag.feedback import record_event, record_feedback
from code_rag.executions import execution_stats, list_executions, record_execution
from code_rag.repomap import build_repomap
from code_rag.service import health
from code_rag.source_link import source_url
from code_rag.trace import trace


def _search(*args, **kwargs):
    mode = str(kwargs.pop("mode", "") or "").lower()
    language = str(kwargs.pop("language", "") or "")
    path_filter = str(kwargs.pop("path_filter", "") or "")
    if mode in {"regex", "symbol"}:
        from code_rag.zoekt import search_zoekt

        return search_zoekt(
            *args, mode=mode, language=language, path_filter=path_filter, **kwargs
        )
    backend = os.environ.get("SCIPAL_CODE_SEARCH_BACKEND", "hybrid").strip().lower()
    if backend == "bm25":
        from code_rag.bm25 import search_bm25

        return search_bm25(*args, **kwargs)
    if backend == "hybrid":
        from code_rag.hybrid import search_hybrid

        return search_hybrid(*args, **kwargs)
    if backend == "bm25_map":
        from code_rag.rerank import search_bm25_map

        return search_bm25_map(*args, **kwargs)
    from code_rag.search import search

    return search(*args, **kwargs)


def _parse_token_scope(value) -> dict:
    """Parse one SCIPAL_CODE_TOKENS entry into workspace/library scopes."""
    if isinstance(value, str):
        value = {"workspace_id": value}
    if not isinstance(value, dict):
        raise ValueError("token scope must be a string or object")
    workspaces = set()
    single = value.get("workspace_id") or value.get("workspace")
    if single:
        workspaces.add(str(single).strip())
    for item in value.get("workspaces") or value.get("workspace_ids") or []:
        text = str(item).strip()
        if text:
            workspaces.add(text)
    libraries = {
        str(item).strip()
        for item in (value.get("library_ids") or value.get("libraries") or [])
        if str(item).strip()
    }
    if not workspaces:
        raise ValueError("scoped code token requires a workspace id")
    return {"workspaces": workspaces, "libraries": libraries}


def create_app() -> Flask:
    app = Flask(__name__)
    logger = logging.getLogger(__name__)
    production = (
        os.environ.get("APP_MODE", "").strip().upper() == "PROD_MODE"
        or os.environ.get("SCIPAL_ENV", "").strip().lower() in {"prod", "production"}
    )
    if production and not os.environ.get("SCIPAL_CODE_TOKENS", "").strip():
        raise RuntimeError(
            "SCIPAL_CODE_TOKENS is required in production; the shared "
            "SCIPAL_INTERNAL_TOKEN is not accepted for code-api"
        )

    @app.before_request
    def _require_internal_token():
        g.code_token_scope = None
        supplied = request.headers.get("X-SCIPAL-Internal-Token", "")
        scoped_raw = os.environ.get("SCIPAL_CODE_TOKENS", "").strip()
        scope = None
        if scoped_raw:
            try:
                tokens = json.loads(scoped_raw)
                if not isinstance(tokens, dict) or not tokens:
                    raise ValueError("SCIPAL_CODE_TOKENS must be a non-empty object")
            except (ValueError, json.JSONDecodeError) as exc:
                logger.error("invalid SCIPAL_CODE_TOKENS configuration: %s", exc)
                return jsonify({
                    "error": "code API token configuration is invalid",
                    "code": "code_token_config_invalid",
                }), 503
            for token, value in tokens.items():
                if not isinstance(token, str) or not token:
                    continue
                if hmac.compare_digest(token.encode("utf-8"), supplied.encode("utf-8")):
                    try:
                        scope = _parse_token_scope(value)
                    except ValueError as exc:
                        logger.error("invalid code token scope: %s", exc)
                        return jsonify({
                            "error": "code API token configuration is invalid",
                            "code": "code_token_config_invalid",
                        }), 503
                    break
            if scope is None:
                return jsonify({"error": "unauthorized"}), 401
        else:
            expected = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
            if not expected:
                return jsonify(
                    {
                        "error": "code API authentication is not configured",
                        "code": "code_auth_not_configured",
                    }
                ), 503
            if not hmac.compare_digest(
                expected.encode("utf-8"), supplied.encode("utf-8")
            ):
                return jsonify({"error": "unauthorized"}), 401
        g.code_token_scope = scope
        library_id = (request.view_args or {}).get("library_id", "")
        if library_id:
            workspace = request.headers.get("X-SCIPAL-Workspace-Id", "").strip()
            required = os.environ.get(
                "SCIPAL_CODE_WORKSPACE_REQUIRED", "1"
            ).strip().lower() not in {"0", "false", "no", "off"}
            if required and not workspace:
                return jsonify({"error": "workspace required"}), 403
            if scope is not None:
                if not workspace:
                    return jsonify({"error": "workspace required"}), 403
                if workspace not in scope["workspaces"]:
                    logger.warning(
                        "code token scope denied workspace=%s library=%s",
                        workspace, library_id,
                    )
                    return jsonify({"error": "workspace access denied"}), 403
                if scope["libraries"] and library_id not in scope["libraries"]:
                    logger.warning(
                        "code token scope denied library=%s workspace=%s",
                        library_id, workspace,
                    )
                    return jsonify({"error": "library access denied"}), 403
            if workspace and not authorize_library(library_id, workspace):
                return jsonify({"error": "library access denied"}), 403
            if scope is not None and workspace:
                logger.info(
                    "code token scope allowed workspace=%s library=%s",
                    workspace, library_id,
                )
        return None

    def _read_dsn() -> str:
        return os.environ.get("SCIPAL_CODE_READ_DSN") or os.environ.get("SCIPAL_CODE_DSN", "")

    def _write_dsn() -> str:
        explicit = (
            os.environ.get("SCIPAL_CODE_WRITE_DSN")
            or os.environ.get("SCIPAL_CODE_DSN")
        )
        if explicit:
            return explicit
        if os.environ.get("SCIPAL_CODE_ALLOW_READER_WRITE", "").strip().lower() in {
            "1", "true", "yes", "on",
        }:
            return _read_dsn()
        return ""

    def _write_dsn_source() -> str:
        if os.environ.get("SCIPAL_CODE_WRITE_DSN"):
            return "write"
        if os.environ.get("SCIPAL_CODE_DSN"):
            return "code"
        if os.environ.get("SCIPAL_CODE_ALLOW_READER_WRITE", "").strip().lower() in {
            "1", "true", "yes", "on",
        } and _read_dsn():
            return "read_fallback"
        return "missing"

    def _dsn() -> str:
        return _read_dsn()

    @app.get("/health")
    def health_route():
        result = health()
        result["write_dsn_configured"] = bool(_write_dsn())
        result["write_dsn_source"] = _write_dsn_source()
        return jsonify(result)

    @app.get("/libraries/<library_id>/status")
    def status(library_id: str):
        try:
            result = health()
            with connection(_dsn()) as conn:
                active = conn.execute(
                    "SELECT snapshot_id FROM code_rag.code_snapshots "
                    "WHERE library_id=%s AND is_active LIMIT 1",
                    (library_id,),
                ).fetchone()
                result["library"] = {
                    "library_id": library_id,
                    "active_snapshot": active["snapshot_id"] if active else "",
                    "snapshots": conn.execute(
                        "SELECT count(*) AS n FROM code_rag.code_snapshots WHERE library_id=%s",
                        (library_id,),
                    ).fetchone()["n"],
                    "units": conn.execute(
                        "SELECT count(*) AS n FROM code_rag.code_units WHERE library_id=%s",
                        (library_id,),
                    ).fetchone()["n"],
                }
            return jsonify(result)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    def _filter_hits(hits: list[dict], *, language: str = "", path_filter: str = "") -> list[dict]:
        if not language and not path_filter:
            return hits
        extensions = {"python": (".py",), "r": (".r",), "rmd": (".rmd",),
                      "nextflow": (".nf",), "javascript": (".js",), "typescript": (".ts",)}
        allowed = extensions.get(language.lower(), ()) if language else ()
        needle = path_filter.lower()
        return [
            hit for hit in hits
            if (not needle or needle in str(hit.get("path") or "").lower())
            and (not allowed or str(hit.get("path") or "").lower().endswith(allowed))
        ]

    def _enrich_sources(hits: list[dict], library_id: str) -> list[dict]:
        if not hits:
            return hits
        relevant = [
            hit for hit in hits
            if str(hit.get("unit_type") or "") != "match"
        ]
        snapshot_ids = sorted({
            str(hit.get("snapshot_id") or "")
            for hit in relevant
            if str(hit.get("snapshot_id") or "")
        })
        needs_active = any(
            not str(hit.get("snapshot_id") or "") for hit in relevant
        )
        if not snapshot_ids and not needs_active:
            return hits
        fields = (
            "SELECT sn.snapshot_id,s.repo_url,s.license,s.source_type,"
            "s.archive_sha256,s.sbom_json,sn.commit_sha,sn.ref,sn.package_version,"
            "e.environment_id,e.manager,e.base_version "
            "FROM code_rag.code_snapshots sn "
            "JOIN code_rag.code_sources s ON s.source_id=sn.source_id "
            "LEFT JOIN LATERAL (SELECT e.environment_id,e.manager,e.base_version "
            "FROM code_rag.code_environments e WHERE e.snapshot_id=sn.snapshot_id "
            "ORDER BY e.created_at DESC LIMIT 1) e ON true "
        )
        rows = []
        active_row = None
        try:
            with connection(_dsn()) as conn:
                if snapshot_ids:
                    rows = conn.execute(
                        fields
                        + "WHERE sn.library_id=%s AND sn.snapshot_id = ANY(%s)",
                        (library_id, snapshot_ids),
                    ).fetchall()
                if needs_active or not snapshot_ids:
                    active_row = conn.execute(
                        fields
                        + "WHERE sn.library_id=%s AND sn.is_active "
                        "ORDER BY sn.created_at DESC LIMIT 1",
                        (library_id,),
                    ).fetchone()
        except Exception:
            rows = []
            active_row = None
        by_snapshot = {row["snapshot_id"]: row for row in rows}
        for hit in hits:
            if str(hit.get("unit_type")) == "match":
                continue
            snapshot_id = str(hit.get("snapshot_id") or "")
            row = by_snapshot.get(snapshot_id) if snapshot_id else active_row
            if not row:
                continue
            repo_url = row["repo_url"]
            license_id = row.get("license") or ""
            source_type = row.get("source_type") or ""
            archive_sha256 = row.get("archive_sha256") or ""
            sbom = row.get("sbom_json") if isinstance(row.get("sbom_json"), dict) else {}
            commit = row["commit_sha"]
            ref = row["ref"]
            package_version = row["package_version"] or ref
            environment_id = row["environment_id"]
            manager = row["manager"]
            base_version = row["base_version"]
            hit["repo_url"] = repo_url
            hit["commit_sha"] = commit
            hit["ref"] = ref or ""
            hit["package_version"] = package_version or ref or ""
            hit["environment_id"] = environment_id or ""
            hit["environment_manager"] = manager or ""
            hit["environment_base_version"] = base_version or ""
            hit["license"] = license_id
            hit["source_type"] = source_type
            hit["archive_sha256"] = archive_sha256
            hit["sbom"] = sbom
            hit["source_url"] = source_url(
                repo_url,
                commit,
                str(hit.get("path") or ""),
                int(hit.get("start_line") or 0),
                int(hit.get("end_line") or 0),
            )
        return hits

    @app.get("/libraries")
    def libraries_route():
        try:
            with connection(_dsn()) as conn:
                rows = conn.execute(
                    "SELECT s.library_id,s.repo_url,s.license,sn.snapshot_id,sn.commit_sha,"
                    "(SELECT count(*) FROM code_rag.code_units u WHERE u.library_id=s.library_id "
                    " AND u.snapshot_id=sn.snapshot_id AND u.unit_type <> 'file') AS units,"
                    "(SELECT count(*) FROM code_rag.code_files f WHERE f.library_id=s.library_id "
                    " AND f.snapshot_id=sn.snapshot_id) AS files "
                    "FROM code_rag.code_sources s JOIN code_rag.code_snapshots sn "
                    "ON sn.library_id=s.library_id AND sn.is_active ORDER BY s.library_id"
                ).fetchall()
            scope = getattr(g, "code_token_scope", None)
            result = []
            for row in rows:
                library_id = row["library_id"]
                if scope is not None:
                    if scope["libraries"] and library_id not in scope["libraries"]:
                        continue
                    if not any(
                        authorize_library(library_id, workspace)
                        for workspace in scope["workspaces"]
                    ):
                        continue
                result.append({
                    "library_id": library_id, "repo_url": row["repo_url"],
                    "license": row["license"], "snapshot_id": row["snapshot_id"],
                    "commit_sha": row["commit_sha"], "units": row["units"],
                    "files": row["files"],
                })
            return jsonify({"libraries": result})
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    def _active_snapshot(conn, library_id: str, snapshot_id: str) -> str:
        if snapshot_id:
            return snapshot_id
        row = conn.execute(
            "SELECT snapshot_id FROM code_rag.code_snapshots WHERE library_id=%s AND is_active LIMIT 1",
            (library_id,),
        ).fetchone()
        return row["snapshot_id"] if row else ""

    def _file_error(exc: CodeFileError):
        not_found = {
            "active_snapshot_not_found",
            "snapshot_not_found",
            "file_not_found",
            "full_file_missing",
            "unit_not_found",
        }
        if exc.code in not_found:
            status = 404
        elif exc.code in {
            "content_hash_missing",
            "content_hash_mismatch",
            "full_file_ambiguous",
            "full_file_not_text",
            "unit_snapshot_mismatch",
            "unit_file_binding_mismatch",
        }:
            status = 409
        else:
            status = 503
        return jsonify({"error": str(exc), "code": exc.code}), status

    @app.get("/libraries/<library_id>/environment")
    def environment_route(library_id: str):
        try:
            with connection(_dsn()) as conn:
                row = conn.execute(
                    "SELECT e.environment_id,e.language,e.manager,e.manifest_path,"
                    "e.base_version,e.runtime_image,e.project_name "
                    "FROM code_rag.code_environments e "
                    "JOIN code_rag.code_snapshots sn ON sn.snapshot_id=e.snapshot_id "
                    "WHERE sn.library_id=%s AND sn.is_active LIMIT 1",
                    (library_id,),
                ).fetchone()
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)[:300]}), 500
        if not row:
            return jsonify({"library_id": library_id, "environment": None}), 404
        return jsonify({"library_id": library_id, "environment": dict(row)})

    @app.get("/libraries/<library_id>/snapshot")
    def snapshot_route(library_id: str):
        if not _dsn():
            return jsonify({"error": "SCIPAL_CODE_READ_DSN is not configured"}), 503
        try:
            return jsonify(
                get_snapshot(
                    library_id,
                    snapshot_id=str(request.args.get("snapshot_id") or "") or None,
                    dsn=_dsn(),
                )
            )
        except CodeFileError as exc:
            return _file_error(exc)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.get("/libraries/<library_id>/file")
    def full_file_route(library_id: str):
        path = str(request.args.get("path") or "")
        unit_id = str(request.args.get("unit_id") or "")
        if bool(path) == bool(unit_id):
            return jsonify({"error": "exactly one of path or unit_id is required"}), 400
        if not _dsn():
            return jsonify({"error": "SCIPAL_CODE_READ_DSN is not configured"}), 503
        snapshot_id = str(request.args.get("snapshot_id") or "") or None
        try:
            if path:
                result = get_full_file(
                    library_id,
                    path,
                    snapshot_id=snapshot_id,
                    dsn=_dsn(),
                )
            else:
                result = get_file_for_unit(
                    library_id,
                    unit_id,
                    snapshot_id=snapshot_id,
                    dsn=_dsn(),
                )
            return jsonify(result)
        except CodeFileError as exc:
            return _file_error(exc)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.get("/libraries/<library_id>/tree")
    def tree_route(library_id: str):
        prefix = str(request.args.get("path") or "").strip()
        try:
            with connection(_dsn()) as conn:
                snapshot_id = _active_snapshot(
                    conn, library_id, str(request.args.get("snapshot_id") or "")
                )
                if not snapshot_id:
                    return jsonify({"error": "no active snapshot"}), 404
                rows = conn.execute(
                    "SELECT path,language FROM code_rag.code_files "
                    "WHERE library_id=%s AND snapshot_id=%s AND (%s='' OR path LIKE %s) "
                    "ORDER BY path LIMIT 5000",
                    (library_id, snapshot_id, prefix, prefix + "%"),
                ).fetchall()
            return jsonify({"library_id": library_id, "snapshot_id": snapshot_id,
                            "files": [{"path": row["path"], "language": row["language"]} for row in rows]})
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.get("/libraries/<library_id>/outline")
    def outline_route(library_id: str):
        path = str(request.args.get("path") or "").strip()
        if not path:
            return jsonify({"error": "path is required"}), 400
        try:
            with connection(_dsn()) as conn:
                snapshot_id = _active_snapshot(
                    conn, library_id, str(request.args.get("snapshot_id") or "")
                )
                if not snapshot_id:
                    return jsonify({"error": "no active snapshot"}), 404
                rows = conn.execute(
                    "SELECT symbol_name,unit_type,start_line,end_line,unit_id "
                    "FROM code_rag.code_symbols WHERE library_id=%s AND snapshot_id=%s AND path=%s "
                    "ORDER BY start_line LIMIT 1000",
                    (library_id, snapshot_id, path),
                ).fetchall()
            return jsonify({"library_id": library_id, "path": path,
                            "symbols": [{"symbol_name": row["symbol_name"], "unit_type": row["unit_type"],
                                         "start_line": row["start_line"], "end_line": row["end_line"],
                                         "unit_id": row["unit_id"]}
                                        for row in rows]})
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.post("/libraries/<library_id>/search")
    def search_route(library_id: str):
        body = request.get_json(silent=True) or {}
        raw_query = str(body.get("query") or "").strip()
        if not raw_query:
            return jsonify({"error": "query is required"}), 400
        if not _write_dsn():
            return jsonify({
                "error": "SCIPAL_CODE_WRITE_DSN is not configured",
                "code": "code_write_dsn_not_configured",
            }), 503
        parsed = parse_query(raw_query)
        query = parsed.query
        if not query:
            return jsonify({"error": "query is required"}), 400
        try:
            started = time.perf_counter()
            top_k = max(1, min(int(body.get("top_k") or 10), 50))
            mode = str(body.get("mode") or parsed.mode or "")
            language = str(body.get("language") or parsed.language or "")
            path_filter = str(body.get("path_filter") or parsed.path_filter or "")
            hits = _search(
                query,
                library_id=library_id,
                top_k=top_k,
                snapshot_id=str(body.get("snapshot_id") or ""),
                mode=mode,
                language=language,
                path_filter=path_filter,
            )
            hits = _filter_hits(hits, language=language, path_filter=path_filter)
            hits = _enrich_sources(hits, library_id)
            event_id = record_event(
                dsn=_write_dsn(),
                library_id=library_id,
                query=query,
                mode=mode,
                backend=os.environ.get("SCIPAL_CODE_SEARCH_BACKEND", "hybrid"),
                top_k=top_k,
                latency_ms=(time.perf_counter() - started) * 1000,
                hits=hits,
                workspace_id=request.headers.get("X-SCIPAL-Workspace-Id", ""),
            )
            return jsonify({"query": query, "library_id": library_id, "event_id": event_id, "hits": hits})
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.post("/libraries/<library_id>/feedback")
    def feedback_route(library_id: str):
        body = request.get_json(silent=True) or {}
        if not _write_dsn():
            return jsonify({
                "error": "SCIPAL_CODE_WRITE_DSN is not configured",
                "code": "code_write_dsn_not_configured",
            }), 503
        ok, error = record_feedback(
            dsn=_write_dsn(),
            library_id=library_id,
            event_id=str(body.get("event_id") or ""),
            verdict=str(body.get("verdict") or ""),
            expected_path=str(body.get("expected_path") or ""),
            note=str(body.get("note") or ""),
        )
        if not ok:
            return jsonify({"error": error}), 400
        return jsonify({"ok": True})

    @app.post("/libraries/<library_id>/executions")
    def execution_create(library_id: str):
        body = request.get_json(silent=True) or {}
        header_workspace = request.headers.get("X-SCIPAL-Workspace-Id", "").strip()
        body_workspace = str(body.get("workspace_id") or "").strip()
        scope = getattr(g, "code_token_scope", None)
        if scope is not None:
            if not header_workspace or header_workspace not in scope["workspaces"]:
                return jsonify({"error": "workspace access denied"}), 403
            if body_workspace and body_workspace not in scope["workspaces"]:
                return jsonify({"error": "workspace access denied"}), 403
        if header_workspace and body_workspace and body_workspace != header_workspace:
            return jsonify({"error": "workspace_id does not match request workspace"}), 400
        if not _write_dsn():
            return jsonify({
                "error": "SCIPAL_CODE_WRITE_DSN is not configured",
                "code": "code_write_dsn_not_configured",
            }), 503
        try:
            execution_id = record_execution(
                dsn=_write_dsn(),
                library_id=library_id,
                proposal_id=str(body.get("proposal_id") or ""),
                status=str(body.get("status") or ""),
                exit_code=body.get("exit_code"),
                duration_seconds=body.get("duration_seconds"),
                test_module=str(body.get("test_module") or ""),
                image=str(body.get("image") or ""),
                workspace_id=body_workspace or header_workspace,
                error=str(body.get("error") or ""),
            )
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)[:500]}), 500
        return jsonify({"execution_id": execution_id}), 201

    @app.get("/libraries/<library_id>/executions/stats")
    def execution_stats_route(library_id: str):
        try:
            days = int(request.args.get("days") or 30)
        except ValueError:
            days = 30
        try:
            return jsonify(execution_stats(dsn=_dsn(), library_id=library_id, days=days))
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)[:500]}), 500

    @app.get("/libraries/<library_id>/executions")
    def execution_list(library_id: str):
        try:
            limit = int(request.args.get("limit") or 50)
        except ValueError:
            limit = 50
        try:
            rows = list_executions(dsn=_dsn(), library_id=library_id, limit=limit)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)[:500]}), 500
        return jsonify({"library_id": library_id, "executions": rows})

    @app.get("/libraries/<library_id>/context")
    def context_route(library_id: str):
        unit_id = str(request.args.get("unit_id") or "").strip()
        if not unit_id:
            return jsonify({"error": "unit_id is required"}), 400
        try:
            result = build_context(
                unit_id=unit_id,
                library_id=library_id,
                dsn=_dsn(),
                max_neighbors=max(1, min(int(request.args.get("max_neighbors") or 10), 50)),
                direction=str(request.args.get("direction") or "out"),
                max_tokens=max(200, min(int(request.args.get("max_tokens") or 4000), 20000)),
            )
            unit = dict(result.get("unit") or {})
            unit["unit_type"] = unit.get("unit_type") or "code"
            result["target"] = _enrich_sources([unit], library_id)[0]
            result["source_url"] = result["target"].get("source_url", "")
            return jsonify(result)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.get("/libraries/<library_id>/map")
    def map_route(library_id: str):
        try:
            result = build_repomap(
                library_id=library_id,
                snapshot_id=str(request.args.get("snapshot_id") or ""),
                max_tokens=max(200, min(int(request.args.get("max_tokens") or 2000), 20000)),
                query=str(request.args.get("query") or ""),
                dsn=_dsn(),
            )
            return jsonify(result)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    @app.get("/libraries/<library_id>/trace")
    def trace_route(library_id: str):
        unit_id = str(request.args.get("unit_id") or "").strip()
        if not unit_id:
            return jsonify({"error": "unit_id is required"}), 400
        try:
            result = trace(
                unit_id=unit_id,
                library_id=library_id,
                direction=str(request.args.get("direction") or "both"),
                max_hops=int(request.args.get("max_hops") or 2),
                max_nodes=int(request.args.get("max_nodes") or 30),
            )
            return jsonify(result)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 503

    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5010)
    args = parser.parse_args()
    create_app().run(host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
