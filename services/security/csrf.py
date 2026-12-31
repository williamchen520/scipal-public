"""Double-submit CSRF for cookie sessions (RFC: app/api subdomains)."""

from __future__ import annotations

import hmac
import os
import secrets

from flask import Flask, jsonify, request, session

from services.security.compare import safe_equals

COOKIE = "scipal_csrf"
HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
EXEMPT_PATHS = {"/api/auth/login", "/api/auth/logout"}


def required() -> bool:
    # Fail closed: CSRF stays enabled unless an operator explicitly opts out.
    value = os.environ.get("SCIPAL_CSRF_REQUIRED", "1").strip().lower()
    return value not in {"0", "false", "no", "off"}


def issue(response):
    if not request.path.startswith("/api/"):
        return response
    if request.cookies.get(COOKIE):
        return response
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        COOKIE,
        token,
        max_age=8 * 3600,
        secure=request.is_secure,
        httponly=False,
        samesite="Lax",
        path="/",
    )
    return response


def valid() -> bool:
    cookie = request.cookies.get(COOKIE, "")
    header = request.headers.get(HEADER, "")
    return safe_equals(cookie, header)


def check():
    if not required():
        return None
    if request.method in SAFE_METHODS or request.path in EXEMPT_PATHS:
        return None
    if not session.get("user_id"):
        return None
    if request.headers.get("Authorization", "").startswith("Bearer "):
        return None
    if request.headers.get("X-SCIPAL-Internal-Token") or request.headers.get(
        "X-SCIPAL-RAG-Worker-Token"
    ):
        return None
    if valid():
        return None
    return jsonify({"error": "csrf token required", "code": "csrf_required"}), 403


def install(app: Flask) -> None:
    app.after_request(issue)
    app.before_request(check)
