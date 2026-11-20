"""Flask application construction for SciPal.

Step 1 of the app-factory design: construction, env validation, and tenancy
bootstrap move here. Route registration remains in ``api_server.py`` until
Step 2, so the default application and all 316 routes are unchanged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from flask import Flask

PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "data" / "research.db"
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@dataclass(frozen=True)
class AppConfig:
    static_folder: Path = FRONTEND_DIR
    strict_env: bool = True
    bootstrap_tenancy: bool = True


def create_app(config: AppConfig | None = None) -> Flask:
    """Build the Flask object without registering application routes.

    Route registration is intentionally still in ``api_server.py`` in Step 1.
    ``bootstrap_tenancy=False`` is the future contract-mode switch; it is not
    used by the default application yet.
    """
    config = config or AppConfig()
    app = Flask(
        "api_server",
        static_folder=str(config.static_folder),
        static_url_path="",
    )

    if config.strict_env:
        from services.db.env_guard import check_env

        check_env()

    app.secret_key = os.environ.get("SCIPAL_SECRET_KEY") or os.urandom(32)
    try:
        max_body_mb = max(1, int(os.environ.get("SCIPAL_MAX_CONTENT_LENGTH_MB", "128")))
    except ValueError:
        max_body_mb = 128
    app.config.update(
        MAX_CONTENT_LENGTH=max_body_mb * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SCIPAL_SESSION_COOKIE_SECURE", "0") == "1",
    )

    if config.bootstrap_tenancy:
        from services.tenancy import bootstrap_default_workspace

        try:
            bootstrap_default_workspace(db_path=DB_PATH)
        except Exception:
            app.logger.exception("tenancy bootstrap failed")
    return app
