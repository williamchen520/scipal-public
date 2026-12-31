"""Flask application construction and route registration for SciPal.

Step 1 moved construction/env/bootstrap here. Step 2 moves the auth hook and
blueprint registration here. Lazy getters remain in ``api_server.py`` and are
resolved only when a request calls them, avoiding an import cycle.
"""

from __future__ import annotations

import hmac
import os
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from flask import (
    Flask,
    Response,
    g,
    jsonify,
    redirect,
    request,
    send_from_directory,
    session,
)
from services.observability.alerting import register_alerting
from services.observability.logging_setup import configure_logging, init_request_context
from services.observability.tracing import register_tracing
from services.review.task_manager import task_manager
from services.scheduler.project_quota import ProjectQuotaService
from services.security.principal import (
    Principal,
    from_api_token,
    set_current,
    with_workspace_membership,
)
from services.security import csrf
from services.security.compare import safe_equals
from services.security.csp import (
    add_inline_script_nonce,
    content_security_policy,
    create_nonce,
)

PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "data" / "research.db"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

_DESKTOP_CODES: dict[str, tuple[float, str]] = {}
_DESKTOP_CODES_LOCK = threading.Lock()
_DESKTOP_CODE_TTL = 60.0


def create_desktop_exchange_code(ttl_seconds: float = _DESKTOP_CODE_TTL) -> str:
    """Issue a one-time, short-lived code for the desktop shell bootstrap."""
    token = os.environ.get("SCIPAL_DESKTOP_TOKEN", "").strip()
    if not token:
        raise RuntimeError("SCIPAL_DESKTOP_TOKEN is not configured")
    code = secrets.token_urlsafe(32)
    now = time.time()
    ttl = max(1.0, min(float(ttl_seconds), 300.0))
    with _DESKTOP_CODES_LOCK:
        for key, (expires, _) in list(_DESKTOP_CODES.items()):
            if expires <= now:
                _DESKTOP_CODES.pop(key, None)
        _DESKTOP_CODES[code] = (now + ttl, token)
    return code


def _consume_desktop_exchange_code(code: str) -> bool:
    now = time.time()
    with _DESKTOP_CODES_LOCK:
        entry = _DESKTOP_CODES.pop(str(code or ""), None)
    if not entry or entry[0] <= now:
        return False
    current = os.environ.get("SCIPAL_DESKTOP_TOKEN", "").strip()
    return bool(current) and safe_equals(entry[1], current)


@dataclass(frozen=True)
class AppConfig:
    static_folder: Path = FRONTEND_DIR
    strict_env: bool = True
    bootstrap_tenancy: bool = True
    load_plugins: bool = True
    spa_fallback: bool = False


def _api(name: str) -> Callable[..., Any]:
    """Resolve a getter on api_server at request time, not at import time."""

    def resolve(*args: Any, **kwargs: Any) -> Any:
        import api_server

        return getattr(api_server, name)(*args, **kwargs)

    return resolve


def _embed_rows(rows: list[dict[str, Any]]) -> int:
    import api_server

    embedder = api_server.get_embed_rows()
    return embedder(rows) if embedder is not None else 0


def load_project_env(env_path: str | Path | None = None) -> bool:
    """Load the project .env without overriding explicitly supplied variables."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False
    path = Path(env_path) if env_path is not None else PROJECT_ROOT / ".env"
    return bool(load_dotenv(dotenv_path=path, override=False))


def _install_auth_hook(app: Flask) -> None:
    api_token = os.environ.get("SCIPAL_API_TOKEN", "").strip()
    desktop_token = os.environ.get("SCIPAL_DESKTOP_TOKEN", "").strip()
    tokens: dict[str, Any] = {}
    try:
        import json

        tokens = json.loads(os.environ.get("SCIPAL_API_TOKENS", "{}") or "{}")
    except Exception:
        tokens = {}
    if api_token and tokens:
        raise RuntimeError("SCIPAL_API_TOKEN and SCIPAL_API_TOKENS cannot both be set")
    for token_value in (tokens or {}).values():
        if isinstance(token_value, dict) and str(token_value.get("kind") or "").strip().lower() == "user":
            raise RuntimeError(
                "SCIPAL_API_TOKENS cannot configure kind=user; human principals require interactive login"
            )

    default_workspace = os.environ.get("SCIPAL_DEFAULT_WORKSPACE_ID", "ws_default")

    def _establish_desktop_session() -> None:
        desktop_user = (
            os.environ.get("SCIPAL_DESKTOP_USER_ID", "desktop").strip()
            or "desktop"
        )
        desktop_workspace = (
            os.environ.get("SCIPAL_DESKTOP_WORKSPACE_ID", default_workspace).strip()
            or default_workspace
        )
        bootstrap_owner = os.environ.get(
            "SCIPAL_DESKTOP_BOOTSTRAP_OWNER", ""
        ).strip().lower() in {"1", "true", "yes", "on"}
        if bootstrap_owner and desktop_workspace == default_workspace:
            try:
                from services.tenancy import bootstrap_desktop_membership

                bootstrap_desktop_membership(desktop_user, desktop_workspace)
            except Exception:
                app.logger.exception("desktop membership bootstrap failed")
        session.clear()
        session["user_id"] = desktop_user
        session["workspace_id"] = desktop_workspace
        session.permanent = False

    def _url_without_desktop_code() -> str:
        parsed = urlsplit(request.url)
        query = [
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if key != "desktop_code"
        ]
        return urlunsplit(
            ("", "", parsed.path, urlencode(query), parsed.fragment)
        )

    @app.post("/api/desktop/session")
    def _desktop_session():
        if not desktop_token:
            return jsonify({"error": "desktop token is not configured"}), 401
        data = request.get_json(silent=True) or {}
        supplied = str(data.get("token") or "")
        if not supplied or not safe_equals(supplied, desktop_token):
            return jsonify({"error": "invalid desktop token"}), 401
        _establish_desktop_session()
        return jsonify({"ok": True})

    @app.before_request
    def _require_api_token():
        g.principal = None
        g.owner = "anonymous"
        path = request.path
        if request.args.get("desktop_token"):
            return jsonify(
                {
                    "error": (
                        "desktop_token in the URL is not supported; use "
                        "POST /api/desktop/session or a one-time desktop_code"
                    )
                }
            ), 401
        desktop_code = request.args.get("desktop_code")
        if desktop_code:
            if not desktop_token or not _consume_desktop_exchange_code(
                str(desktop_code)
            ):
                return jsonify({"error": "invalid or expired desktop code"}), 401
            _establish_desktop_session()
            if not path.startswith("/api/"):
                return redirect(_url_without_desktop_code(), code=302)
        if not path.startswith("/api/"):
            return None
        if path in ("/api/health", "/api/auth/login", "/api/desktop/session"):
            return None
        if path == "/api/webhooks/h5-digest":
            return None
        if path.endswith("/pdf") and request.args.get("token"):
            from services.security.signed_url import verify_path

            if verify_path(path, request.args.get("token"), request.args.get("expires")):
                return None
            return jsonify({"error": "invalid or expired token"}), 403

        if session.get("user_id"):
            user_id = str(session.get("user_id") or "")
            set_current(
                with_workspace_membership(
                    Principal(
                        user_id=user_id,
                        workspace_id=str(session.get("workspace_id") or default_workspace),
                        kind="user",
                        owner=user_id,
                    )
                )
            )
            return None

        internal = request.headers.get("X-SCIPAL-Internal-Token", "").strip()
        expected_internal = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
        if expected_internal and safe_equals(internal, expected_internal):
            internal_user = os.environ.get("SCIPAL_INTERNAL_USER_ID", "").strip()
            if not internal_user:
                return jsonify({"error": "internal identity not configured"}), 401
            set_current(
                with_workspace_membership(
                    Principal(
                        user_id=internal_user,
                        workspace_id=os.environ.get("SCIPAL_INTERNAL_WORKSPACE_ID", default_workspace),
                        kind="agent",
                        owner=internal_user,
                    )
                )
            )
            return None

        worker = request.headers.get("X-SCIPAL-RAG-Worker-Token", "").strip()
        expected_worker = os.environ.get("SCIPAL_RAG_WORKER_TOKEN", "").strip()
        if expected_worker and safe_equals(worker, expected_worker):
            if not path.startswith("/api/rag/"):
                return jsonify({"error": "worker token is limited to /api/rag/"}), 401
            set_current(
                Principal(
                    user_id="rag_worker",
                    workspace_id=default_workspace,
                    roles=("worker",),
                    kind="worker",
                    owner="rag_worker",
                )
            )
            return None

        auth = request.headers.get("Authorization", "")
        bearer = auth[7:] if auth.startswith("Bearer ") else ""
        if tokens and bearer:
            principal = from_api_token(tokens.get(bearer), default_workspace=default_workspace)
            if principal is not None:
                set_current(principal)
                return None
        elif api_token and bearer and safe_equals(bearer, api_token):
            user_id = os.environ.get("SCIPAL_DEFAULT_USER_ID", "local").strip() or "local"
            set_current(
                Principal(
                    user_id=user_id,
                    workspace_id=default_workspace,
                    roles=("service",),
                    kind="service",
                    owner=user_id,
                )
            )
            return None
        return jsonify(
            {
                "error": "unauthorized",
                "code": "auth_required",
                "hint": "Please sign in or provide a valid service token.",
            }
        ), 401


def _install_static_routes(app: Flask) -> None:
    static_folder = str(app.static_folder or FRONTEND_DIR)

    def _static_response(path: str):
        root = Path(static_folder).resolve()
        candidate = (root / path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return send_from_directory(static_folder, path)
        if candidate.suffix.lower() not in {".html", ".htm"} or not candidate.is_file():
            return send_from_directory(static_folder, path)
        nonce = create_nonce()
        html = add_inline_script_nonce(
            candidate.read_text(encoding="utf-8"), nonce
        )
        response = Response(html, mimetype="text/html")
        response.headers["Content-Security-Policy"] = content_security_policy(nonce)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.route("/")
    def index():
        return _static_response("index.html")

    @app.route("/<path:path>")
    def static_files(path):
        if (
            app.config.get("SCIPAL_SPA_FALLBACK")
            and not path.startswith("api/")
            and not (Path(static_folder) / path).is_file()
        ):
            return _static_response("index.html")
        return _static_response(path)


def _register_blueprints(app: Flask) -> None:
    from routes.abstracts import build_abstracts_blueprint
    from routes.bio import build_bio_blueprint
    from routes.audit_queue import build_audit_queue_blueprint
    from routes.agent_tasks import build_agent_tasks_blueprint
    from routes.arbitration import build_arbitration_blueprint
    from routes.artifacts import build_artifacts_blueprint
    from routes.claims import build_claims_blueprint
    from routes.code_libraries import build_code_libraries_blueprint
    from routes.core import build_core_blueprint
    from routes.domain_packs import build_domain_packs_blueprint
    from routes.evidence import build_evidence_blueprint
    from routes.experiments import build_experiments_blueprint
    from routes.guard import build_guard_blueprint
    from routes.hypotheses import build_hypotheses_blueprint
    from routes.imports import build_imports_blueprint
    from routes.audit import build_audit_blueprint
    from routes.ingest import build_ingest_blueprint
    from routes.ledger import build_ledger_blueprint
    from routes.libraries import build_libraries_blueprint
    from routes.notes import build_notes_blueprint
    from routes.papers import build_papers_blueprint
    from routes.papers_actions import build_papers_actions_blueprint
    from routes.projects import build_projects_blueprint
    from routes.protocols import build_protocols_blueprint
    from routes.proposals import build_proposals_blueprint
    from routes.qa import build_qa_blueprint
    from routes.rag_control import build_rag_control_blueprint
    from routes.references import build_references_blueprint
    from routes.review_actions import build_review_actions_blueprint
    from routes.reviews import build_reviews_blueprint
    from routes.runs import build_runs_blueprint
    from routes.search import build_search_blueprint
    from routes.search_downloads import build_search_downloads_blueprint
    from routes.system import build_system_blueprint
    from routes.systematic_review import build_systematic_review_blueprint
    from routes.tasks import build_tasks_blueprint
    from routes.tenancy import build_tenancy_blueprint
    from routes.watch import build_watch_blueprint
    from routes.webhooks import build_webhooks_blueprint

    app.register_blueprint(
        build_system_blueprint(db_path=DB_PATH, get_graph=_api("get_graph"), log=app.logger)
    )
    app.register_blueprint(
        build_papers_blueprint(db_path=DB_PATH, get_graph=_api("get_graph"), log=app.logger)
    )
    app.register_blueprint(build_audit_blueprint(db_path=DB_PATH))
    app.register_blueprint(
        build_search_blueprint(
            get_task_manager=_api("_download_task_manager"),
            log=app.logger,
            get_hybrid_retriever=_api("get_hybrid_retriever"),
            db_path=DB_PATH,
        )
    )
    app.register_blueprint(
        build_abstracts_blueprint(db_path=PROJECT_ROOT / "data" / "abstracts.db")
    )
    app.register_blueprint(
        build_reviews_blueprint(
            db_path=DB_PATH,
            log=app.logger,
            get_task_manager=lambda: task_manager,
            get_review_store=_api("get_review_store"),
            get_llm_client=_api("get_llm_client"),
        )
    )
    app.register_blueprint(
        build_review_actions_blueprint(
            get_task_manager=lambda: task_manager,
            get_llm_client=_api("get_llm_client"),
            get_review_generator=_api("get_review_generator"),
            get_review_store=_api("get_review_store"),
            get_outline_store=_api("get_outline_store"),
            get_retriever=_api("get_retriever"),
            db_path=DB_PATH,
            log=app.logger,
        )
    )
    app.register_blueprint(
        build_core_blueprint(db_path=DB_PATH, get_retriever=_api("get_retriever"))
    )
    app.register_blueprint(
        build_evidence_blueprint(
            db_path=DB_PATH,
            get_retriever=_api("get_evidence_retriever"),
            get_fallback_retriever=_api("get_retriever"),
            log=app.logger,
        )
    )
    app.register_blueprint(build_watch_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(build_webhooks_blueprint())
    app.register_blueprint(build_agent_tasks_blueprint())
    app.register_blueprint(build_artifacts_blueprint())
    app.register_blueprint(build_arbitration_blueprint())
    app.register_blueprint(build_hypotheses_blueprint())
    app.register_blueprint(
        build_claims_blueprint(
            db_path=DB_PATH,
            log=app.logger,
            get_llm=_api("get_llm_client"),
            get_retriever=_api("get_retriever"),
        )
    )
    app.register_blueprint(build_proposals_blueprint())
    app.register_blueprint(build_domain_packs_blueprint(log=app.logger))
    app.register_blueprint(build_tenancy_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(build_libraries_blueprint(db_path=str(DB_PATH)))
    app.register_blueprint(
        build_code_libraries_blueprint(db_path=str(DB_PATH), get_llm=_api("get_llm_client"))
    )
    app.register_blueprint(build_rag_control_blueprint())
    app.register_blueprint(build_notes_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(
        build_projects_blueprint(
            db_path=DB_PATH,
            log=app.logger,
            quota_reader=ProjectQuotaService().snapshot,
        )
    )
    app.register_blueprint(build_experiments_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(build_runs_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(build_bio_blueprint(db_path=DB_PATH, log=app.logger))
    app.register_blueprint(
        build_systematic_review_blueprint(db_path=DB_PATH, log=app.logger)
    )
    app.register_blueprint(
        build_qa_blueprint(
            get_qa_service=_api("get_qa_service"),
            get_retriever=_api("get_retriever"),
            get_task_manager=lambda: task_manager,
            db_path=DB_PATH,
        )
    )
    app.register_blueprint(build_imports_blueprint())
    app.register_blueprint(
        build_papers_actions_blueprint(
            db_path=DB_PATH,
            project_root=PROJECT_ROOT,
            get_task_manager=lambda: task_manager,
            log=app.logger,
        )
    )
    app.register_blueprint(
        build_search_downloads_blueprint(
            db_path=DB_PATH,
            project_root=PROJECT_ROOT,
            get_task_manager=lambda: task_manager,
            log=app.logger,
        )
    )
    if os.environ.get("SCIPAL_INGEST_TRACKING", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        try:
            from plugins.ingest_tracking import build_ingest_tracking_blueprint

            app.register_blueprint(build_ingest_tracking_blueprint(log=app.logger))
        except Exception:
            app.logger.exception("ingest tracking plugin failed to initialize")
    app.register_blueprint(
        build_ingest_blueprint(
            get_service=_api("get_ingest_service"),
            log=app.logger,
            embed_rows=_embed_rows,
        )
    )
    app.register_blueprint(build_guard_blueprint(get_guard=_api("get_guard"), log=app.logger))
    app.register_blueprint(build_audit_queue_blueprint())
    app.register_blueprint(build_ledger_blueprint(get_qa_service=_api("get_qa_service")))
    app.register_blueprint(
        build_references_blueprint(get_library=_api("get_reference_library"), log=app.logger)
    )
    app.register_blueprint(
        build_protocols_blueprint(
            get_service=_api("get_protocol_service"),
            log=app.logger,
            get_review_repo=_api("get_review_repository"),
        )
    )
    app.register_blueprint(
        build_tasks_blueprint(
            list_tasks=_api("_unified_list_tasks"),
            get_task=_api("_unified_get_task"),
            subscribe=_api("_unified_subscribe"),
        )
    )


def _install_security_headers(app: Flask) -> None:
    """Baseline headers for direct Flask access; Caddy adds CSP at the edge."""

    @app.after_request
    def _security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


def create_app(config: AppConfig | None = None) -> Flask:
    config = config or AppConfig()
    load_project_env()
    from services.security.model_lock import validate_models_lock

    try:
        validate_models_lock()
    except RuntimeError as exc:
        raise RuntimeError(str(exc)) from exc
    from services.security.enforcement import validate_auth_configuration

    validate_auth_configuration()
    configure_logging()
    app = Flask(
        "api_server",
        static_folder=str(config.static_folder),
        static_url_path="",
    )
    init_request_context(app)
    trusted_proxies = os.environ.get("SCIPAL_TRUSTED_PROXY_IPS", "").strip()
    if trusted_proxies:
        from services.security.proxy_trust import TrustedProxyFix

        try:
            hops = int(os.environ.get("SCIPAL_TRUSTED_PROXY_HOPS", "1").strip() or "1")
            app.wsgi_app = TrustedProxyFix(
                app.wsgi_app, trusted_proxies=trusted_proxies, hops=hops,
            )
        except ValueError as exc:
            raise RuntimeError(f"invalid trusted proxy configuration: {exc}") from exc
    _install_security_headers(app)

    if config.strict_env:
        from services.db.env_guard import check_env

        check_env()

    secret = os.environ.get("SCIPAL_SECRET_KEY", "").strip()
    weak = {
        "replace-with-32-byte-random",
        "replace-with-a-long-random-string",
        "replace-with-another-random",
        "CHANGE_ME_STAGING_SECRET",
        "CHANGE_ME_STAGING_AUDIT_HMAC",
    }

    def _validate_secret(name: str, value: str, minimum: int) -> None:
        if value and (
            value in weak
            or value.lower().startswith(("change_me", "replace-with"))
            or len(value.encode("utf-8")) < minimum
        ):
            raise RuntimeError(
                f"{name} is a placeholder or shorter than {minimum} bytes"
            )

    from services.db.env_guard import LOOPBACK_HOSTS, is_production

    env_name = os.environ.get("SCIPAL_ENV", "").strip().lower()
    prod_mode = os.environ.get("APP_MODE", "").strip().upper() == "PROD_MODE"

    _validate_secret("SCIPAL_SECRET_KEY", secret, 32)
    if not secret:
        if is_production() or prod_mode:
            raise RuntimeError("SCIPAL_SECRET_KEY is required in production mode")
        host = (os.environ.get("SCIPAL_HOST", "") or "127.0.0.1").strip().lower()
        if host not in LOOPBACK_HOSTS:
            raise RuntimeError(
                "SCIPAL_SECRET_KEY is required outside a loopback development host"
            )
        __import__("sys").stderr.write(
            "WARNING SCIPAL_SECRET_KEY is not configured; using an ephemeral key "
            "for loopback development (sessions reset on restart)\n"
        )
        secret = os.urandom(32)
    app.secret_key = secret
    url_secret = os.environ.get("SCIPAL_URL_SECRET", "").strip()
    _validate_secret("SCIPAL_URL_SECRET", url_secret, 16)
    audit_hmac = os.environ.get("SCIPAL_AUDIT_HMAC_KEY", "").strip()
    _validate_secret("SCIPAL_AUDIT_HMAC_KEY", audit_hmac, 32)
    if (is_production() or prod_mode) and not url_secret:
        raise RuntimeError("SCIPAL_URL_SECRET is required in production")

    try:
        max_body_mb = max(1, int(os.environ.get("SCIPAL_MAX_CONTENT_LENGTH_MB", "128")))
    except ValueError:
        max_body_mb = 128
    secure_default = prod_mode or env_name in {
        "prod", "production", "staging", "stage",
    }
    cookie_secure = os.environ.get("SCIPAL_SESSION_COOKIE_SECURE")
    if cookie_secure is None or not cookie_secure.strip():
        cookie_secure_enabled = secure_default
    else:
        raw_secure = cookie_secure.strip().lower()
        if raw_secure not in {"1", "true", "yes", "on", "0", "false", "no", "off"}:
            raise RuntimeError("SCIPAL_SESSION_COOKIE_SECURE must be true or false")
        cookie_secure_enabled = raw_secure in {"1", "true", "yes", "on"}
    app.config.update(
        MAX_CONTENT_LENGTH=max_body_mb * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=cookie_secure_enabled,
        SCIPAL_SPA_FALLBACK=bool(config.spa_fallback),
    )

    # Multi-worker deployments need shared state; PostgreSQL DSNs are required.
    try:
        gunicorn_workers = int(os.environ.get("GUNICORN_WORKERS", "1") or "1")
    except ValueError:
        gunicorn_workers = 1
    if gunicorn_workers > 1 and not any(
        os.environ.get(name, "").strip()
        for name in ("SCIPAL_CORE_DSN", "SCIPAL_AUTH_DSN", "SCIPAL_PG_DSN")
    ):
        raise RuntimeError(
            "GUNICORN_WORKERS > 1 requires a PostgreSQL DSN "
            "(SCIPAL_CORE_DSN/SCIPAL_AUTH_DSN/SCIPAL_PG_DSN)"
        )

    if config.bootstrap_tenancy:
        from services.tenancy import bootstrap_default_workspace

        try:
            bootstrap_default_workspace(db_path=DB_PATH)
        except Exception:
            app.logger.exception("tenancy bootstrap failed")

    _install_auth_hook(app)
    from services.security.enforcement import install_authorization_hook

    install_authorization_hook(app)
    from services.security.human_action import install_human_action_gate

    install_human_action_gate(app, path_prefix="/api/data/artifacts/", methods=("PUT",))
    csrf.install(app)
    register_alerting(app)
    register_tracing(app)
    _register_blueprints(app)
    _install_static_routes(app)

    if config.load_plugins:
        from plugins.registry import load_enabled

        loaded = load_enabled(app)
        if loaded:
            print(f"PLUGINS_LOADED {','.join(loaded)}")
    return app
