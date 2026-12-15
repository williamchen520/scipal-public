"""Tenant-to-main connector (E3).

The connector exchanges an authenticated tenant principal for a short-lived
signed token. It never forwards a DSN or a database account. Actual read
routing belongs to E4; this module only defines the token and HTTP boundary.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Iterable
from urllib.parse import urlparse

from services.federation import catalog
from services.tenancy.capabilities import Principal, require_capability

MAX_TTL_SECONDS = 300
AUDIENCE = "main"
ALLOWED_SCOPES = frozenset({"main"})


class ConnectorError(ValueError):
    """Invalid connector grant or token."""


@dataclass(frozen=True)
class ConnectorGrant:
    token: str
    tenant_id: str
    library_id: str
    scopes: tuple[str, ...]
    expires_at: int
    audience: str = AUDIENCE


def _secret() -> bytes:
    value = str(os.environ.get("SCIPAL_CONNECTOR_SECRET", "") or "").strip()
    if not value:
        raise ConnectorError("SCIPAL_CONNECTOR_SECRET is not configured")
    return value.encode("utf-8")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: bytes, secret: bytes) -> str:
    return _b64(hmac.new(secret, payload, hashlib.sha256).digest())


def issue_connector_token(
    principal: Principal,
    *,
    tenant_id: str,
    library_id: str,
    scopes: Iterable[str] = ("main",),
    ttl_seconds: int = MAX_TTL_SECONDS,
    now: int | None = None,
) -> ConnectorGrant:
    if not str(tenant_id or "").strip() or not str(library_id or "").strip():
        raise ConnectorError("tenant_id and library_id are required")
    require_capability(principal, "tenant.read", f"tenant:{tenant_id}")
    if ttl_seconds < 1 or ttl_seconds > MAX_TTL_SECONDS:
        raise ConnectorError(f"ttl must be between 1 and {MAX_TTL_SECONDS} seconds")
    requested = tuple(sorted({str(item).strip() for item in scopes if str(item).strip()}))
    if not requested or not set(requested) <= ALLOWED_SCOPES:
        raise ConnectorError("connector only allows main scope")

    links = catalog.list_links(principal, tenant_id)
    link = next((row for row in links if str(row.get("library_id") or "") == library_id), None)
    if not link:
        raise ConnectorError("library is not linked for this tenant")
    if "main" not in set(link.get("allowed_scopes") or []):
        raise ConnectorError("library federation does not allow main scope")
    catalog.resolve_catalog_scope(principal, tenant_id, "main")

    issued_at = int(time.time() if now is None else now)
    expires_at = issued_at + int(ttl_seconds)
    claims = {
        "aud": AUDIENCE,
        "sub": principal.user_id,
        "tenant_id": tenant_id,
        "library_id": library_id,
        "scopes": list(requested),
        "iat": issued_at,
        "exp": expires_at,
        "jti": uuid.uuid4().hex,
    }
    payload = json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
    token = _b64(payload) + "." + _sign(payload, _secret())
    return ConnectorGrant(
        token=token,
        tenant_id=tenant_id,
        library_id=library_id,
        scopes=requested,
        expires_at=expires_at,
    )


def verify_connector_token(token: str, *, now: int | None = None) -> dict[str, Any]:
    parts = str(token or "").split(".")
    if len(parts) != 2:
        raise ConnectorError("malformed connector token")
    payload_text, signature = parts
    try:
        payload = _unb64(payload_text)
        expected = _sign(payload, _secret())
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError("malformed connector token") from exc
    if not hmac.compare_digest(signature, expected):
        raise ConnectorError("connector token signature mismatch")
    try:
        claims = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ConnectorError("malformed connector token claims") from exc
    if not isinstance(claims, dict):
        raise ConnectorError("malformed connector token claims")
    if claims.get("aud") != AUDIENCE:
        raise ConnectorError("connector token audience must be main")
    if set(claims.get("scopes") or []) - ALLOWED_SCOPES:
        raise ConnectorError("connector token scope is not allowed")
    current = int(time.time() if now is None else now)
    if int(claims.get("exp") or 0) <= current:
        raise ConnectorError("connector token expired")
    return claims


class ConnectorClient:
    """HTTP client for the main gateway. It never holds a database DSN."""

    def __init__(self, base_url: str, token: str, *, http_get: Callable[..., Any] | None = None) -> None:
        parsed = urlparse(str(base_url or ""))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ConnectorError("main gateway base_url must be http(s)")
        self.base_url = str(base_url).rstrip("/")
        self.token = str(token or "")
        if not self.token:
            raise ConnectorError("connector token is required")
        if http_get is None:
            import requests
            http_get = requests.get
        self.http_get = http_get

    def get_main(self, path: str, *, params: dict[str, Any] | None = None, timeout: int = 10) -> Any:
        url = self.base_url + "/" + str(path or "").lstrip("/")
        response = self.http_get(
            url,
            params=params or {},
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json()
