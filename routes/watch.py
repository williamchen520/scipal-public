"""Watch HTTP API: profiles, discovery, runs, digest, read state."""

from __future__ import annotations

import threading
import time

from flask import Blueprint, Response, g, jsonify, request

from services.security.request_scope import current_actor_scope
from services.watch import discovery, pg_read, pg_store, repo, runner
from services.watch.errors import WatchStoreError
from services.watch.profile_config import normalize_profile_row


def build_watch_blueprint(*, db_path, log, store=None, run_profile=None) -> Blueprint:
    bp = Blueprint("watch", __name__, url_prefix="/api/watch")
    topic_refresh_lock = threading.Lock()
    topic_last_refresh: dict[str, float] = {}

    @bp.errorhandler(WatchStoreError)
    def _watch_store_unavailable(exc):
        log.error("watch store unavailable: %s", exc)
        return jsonify(
            {
                "error": (
                    "watch requires PostgreSQL; set SCIPAL_CORE_DSN/SCIPAL_PG_DSN "
                    "and apply the deploy/sql migrations"
                )
            }
        ), 503

    @bp.before_request
    def _set_owner():
        owner, workspace_id = current_actor_scope(db_path)
        if not owner or not workspace_id:
            return jsonify({"error": "authentication required"}), 401
        g.owner = owner
        g.watch_workspace = workspace_id

    def _owner() -> str:
        return getattr(g, "owner", "")

    def _workspace() -> str:
        return getattr(g, "watch_workspace", "")

    def _store():
        return store or pg_store

    def _owned_run(conn, run_id: int):
        row = _store().get_run(conn, run_id)
        if row and (
            (row.get("owner") or "default") != _owner()
            or (row.get("workspace_id") or "ws_default") != _workspace()
        ):
            return None
        return row

    def _item_visible(row) -> bool:
        if isinstance(row, dict):
            owner = row.get("owner")
            workspace_id = row.get("workspace_id")
        else:
            owner = row["owner"]
            workspace_id = row["workspace_id"]
        return (owner or "default") == _owner() and (
            workspace_id or "ws_default"
        ) == _workspace()

    @bp.route("/profiles", methods=["GET", "POST"])
    def profiles():
        conn = _store().connect(db_path)
        try:
            owner = _owner()
            workspace_id = _workspace()
            if request.method == "GET":
                return jsonify(
                    {
                        "profiles": [
                            normalize_profile_row(row)
                            for row in (
                                pg_read.list_profiles(owner, workspace_id)
                                if pg_read.enabled()
                                else _store().list_profiles(conn, owner, workspace_id)
                            )
                        ]
                    }
                )
            data = request.get_json(silent=True) or {}
            if not (data.get("name") or "").strip():
                return jsonify({"error": "name required"}), 400
            data["owner"] = owner
            data["workspace_id"] = workspace_id
            try:
                profile_id = _store().create_profile(conn, data)
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"profile_id": profile_id}), 201
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/profiles/<int:profile_id>", methods=["GET", "PUT", "DELETE"])
    def profile(profile_id: int):
        conn = _store().connect(db_path)
        try:
            owner = _owner()
            workspace_id = _workspace()
            row = (
                pg_read.get_profile(profile_id, owner, workspace_id)
                if pg_read.enabled()
                else _store().get_profile(conn, profile_id, owner, workspace_id)
            )
            if not row:
                return jsonify({"error": "profile not found"}), 404
            if request.method == "GET":
                return jsonify(normalize_profile_row(row))
            if request.method == "PUT":
                try:
                    _store().update_profile(
                        conn, profile_id, request.get_json(silent=True) or {}
                    )
                except ValueError as exc:
                    return jsonify({"error": str(exc)}), 400
                return jsonify(
                    _store().get_profile(conn, profile_id, owner, workspace_id)
                )
            _store().delete_profile(conn, profile_id)
            return jsonify({"ok": True})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/profiles/<int:profile_id>/journals", methods=["GET", "PUT"])
    def journals(profile_id: int):
        conn = _store().connect(db_path)
        try:
            if not _store().get_profile(conn, profile_id, _owner(), _workspace()):
                return jsonify({"error": "profile not found"}), 404
            if request.method == "GET":
                return jsonify({"journals": _store().list_journals(conn, profile_id)})
            data = request.get_json(silent=True) or {}
            entries = data.get("journals") or []
            for entry in entries:
                entry.setdefault("source", "manual")
            _store().set_journals(conn, profile_id, entries, _workspace())
            return jsonify({"journals": _store().list_journals(conn, profile_id)})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/profiles/<int:profile_id>/discover", methods=["POST"])
    def discover(profile_id: int):
        conn = _store().connect(db_path)
        try:
            profile = _store().get_profile(conn, profile_id, _owner(), _workspace())
            if not profile:
                return jsonify({"error": "profile not found"}), 404
            entries = discovery.discover_journals(conn, profile)
            return jsonify({"journals": entries})
        except Exception as exc:  # noqa: BLE001
            log.exception("watch discover failed")
            return jsonify({"error": "watch discovery failed"}), 502
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/profiles/<int:profile_id>/run", methods=["POST"])
    def run(profile_id: int):
        conn = _store().connect(db_path)
        try:
            if not _store().get_profile(conn, profile_id, _owner(), _workspace()):
                return jsonify({"error": "profile not found"}), 404
        finally:
            if conn is not None:
                conn.close()
        try:
            result = (run_profile or runner.run_profile)(db_path, profile_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:  # noqa: BLE001
            log.exception("watch run failed")
            return jsonify({"error": "watch run failed"}), 502
        return jsonify(result)

    @bp.route("/profiles/<int:profile_id>/runs", methods=["GET"])
    def runs(profile_id: int):
        conn = _store().connect(db_path)
        try:
            if pg_read.enabled():
                if not pg_read.get_profile(profile_id, _owner(), _workspace()):
                    return jsonify({"error": "profile not found"}), 404
                return jsonify({"runs": pg_read.list_runs(profile_id)})
            if not _store().get_profile(conn, profile_id, _owner(), _workspace()):
                return jsonify({"error": "profile not found"}), 404
            return jsonify({"runs": _store().list_runs(conn, profile_id)})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/runs/<int:run_id>", methods=["GET"])
    def run_detail(run_id: int):
        conn = _store().connect(db_path)
        try:
            row = _owned_run(conn, run_id)
            if not row:
                return jsonify({"error": "run not found"}), 404
            return jsonify(
                {
                    "run": row,
                    "items": pg_read.list_items(run_id)
                    if pg_read.enabled()
                    else _store().list_items(conn, run_id),
                }
            )
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/runs/<int:run_id>/digest.md", methods=["GET"])
    def digest(run_id: int):
        conn = _store().connect(db_path)
        try:
            row = _owned_run(conn, run_id)
            if not row:
                return jsonify({"error": "run not found"}), 404
            return Response(row.get("digest_md") or "", mimetype="text/markdown")
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/profiles/<int:profile_id>/latest", methods=["GET"])
    def latest_profile(profile_id: int):
        conn = _store().connect(db_path)
        try:
            if not _store().get_profile(conn, profile_id, _owner(), _workspace()):
                return jsonify({"error": "profile not found"}), 404
            runs = _store().list_runs(conn, profile_id, limit=1)
            if not runs:
                return jsonify({"run": None, "items": []})
            latest_run = runs[0]
            return jsonify(
                {"run": latest_run, "items": _store().list_items(conn, latest_run["id"])}
            )
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/runs/<int:run_id>/latest", methods=["GET"])
    def latest(run_id: int):
        conn = _store().connect(db_path)
        try:
            row = _owned_run(conn, run_id)
            if not row:
                return jsonify({"error": "run not found"}), 404
            profile_id = row["profile_id"]
            runs = _store().list_runs(conn, profile_id, limit=1)
            latest_run = runs[0] if runs else None
            items = _store().list_items(conn, latest_run["id"]) if latest_run else []
            return jsonify({"run": latest_run, "items": items})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/topics", methods=["GET"])
    def topics():
        query = request.args.get("q", "").strip()
        if not query:
            return jsonify({"error": "缺少 q"}), 400
        if request.args.get("refresh", "").strip().lower() not in {
            "1",
            "true",
            "yes",
            "on",
        }:
            return jsonify(
                {
                    "error": (
                        "explicit refresh required; use /api/watch/topics?q=...&refresh=1"
                    )
                }
            ), 400
        now = time.time()
        with topic_refresh_lock:
            last = topic_last_refresh.get(query, 0.0)
            if now - last < 30.0:
                return jsonify({"error": "topic refresh rate limited"}), 429
            topic_last_refresh[query] = now
        try:
            return jsonify({"topics": discovery.openalex_topic_search(query)})
        except Exception as exc:  # noqa: BLE001
            log.exception("watch topic lookup failed")
            return jsonify({"error": "topic lookup failed"}), 502

    @bp.route("/items/<int:item_id>/read", methods=["POST"])
    def read_item(item_id: int):
        conn = _store().connect(db_path)
        try:
            if pg_store.enabled():
                item = pg_store.get_item(conn, item_id)
                if not item or not _item_visible(item):
                    return jsonify({"error": "item not found"}), 404
                _store().mark_item_read(conn, item_id)
                return jsonify({"ok": True})
            row = conn.execute(
                "SELECT owner, workspace_id FROM watch_items WHERE id = ?", (item_id,)
            ).fetchone()
            if not row or not _item_visible(row):
                return jsonify({"error": "item not found"}), 404
            _store().mark_item_read(conn, item_id)
            return jsonify({"ok": True})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/items/<int:item_id>/feedback", methods=["POST"])
    def feedback(item_id: int):
        conn = _store().connect(db_path)
        try:
            if pg_store.enabled():
                item = pg_store.get_item(conn, item_id)
                if not item or not _item_visible(item):
                    return jsonify({"error": "item not found"}), 404
                data = request.get_json(silent=True) or {}
                value = str(data.get("feedback") or "").strip()
                if value not in {"useful", "not_useful"}:
                    return jsonify({"error": "feedback must be useful or not_useful"}), 400
                _store().set_item_feedback(conn, item_id, value)
                return jsonify({"ok": True, "feedback": value})
            row = conn.execute(
                "SELECT owner, workspace_id FROM watch_items WHERE id = ?", (item_id,)
            ).fetchone()
            if not row or not _item_visible(row):
                return jsonify({"error": "item not found"}), 404
            data = request.get_json(silent=True) or {}
            value = str(data.get("feedback") or "").strip()
            if value not in {"useful", "not_useful"}:
                return jsonify({"error": "feedback must be useful or not_useful"}), 400
            _store().set_item_feedback(conn, item_id, value)
            return jsonify({"ok": True, "feedback": value})
        finally:
            if conn is not None:
                conn.close()

    @bp.route("/runs/<int:run_id>/read-all", methods=["POST"])
    def read_all(run_id: int):
        conn = _store().connect(db_path)
        try:
            if not _owned_run(conn, run_id):
                return jsonify({"error": "run not found"}), 404
            for item in _store().list_items(conn, run_id):
                _store().mark_item_read(conn, item["id"])
            return jsonify({"ok": True})
        finally:
            if conn is not None:
                conn.close()

    return bp
