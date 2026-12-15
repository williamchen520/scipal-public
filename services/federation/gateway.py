"""Federation gateway scope resolution (E4).

The gateway is a policy/dispatch layer. It does not open a database and does
not accept a DSN. main access additionally requires an E3 connector token.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from services.federation import catalog
from services.federation.connector import ConnectorError, verify_connector_token
from services.tenancy.capabilities import Principal

SCOPES = frozenset({"own", "main", "both"})
TARGETS = frozenset({"own", "main"})


class GatewayError(ValueError):
    """Invalid gateway scope/target or token binding."""


def resolve_gateway_scope(
    principal: Principal,
    tenant_id: str,
    requested: str = "own",
    *,
    target: str = "own",
    token: str = "",
) -> str:
    target_value = str(target or "").strip().lower()
    if target_value not in TARGETS:
        raise GatewayError("gateway target must be own or main; tenant peers are forbidden")
    value = str(requested or "own").strip().lower()
    if value not in SCOPES:
        raise GatewayError(f"gateway scope is not allowed: {requested!r}")
    scope = catalog.resolve_catalog_scope(principal, tenant_id, value)
    if target_value == "main":
        if scope not in {"main", "both"}:
            raise GatewayError("main target requires main or both scope")
        try:
            claims = verify_connector_token(token)
        except ConnectorError as exc:
            raise GatewayError("valid connector token is required for main") from exc
        if str(claims.get("tenant_id") or "") != str(tenant_id or ""):
            raise GatewayError("connector token tenant mismatch")
        if "main" not in set(claims.get("scopes") or []):
            raise GatewayError("connector token lacks main scope")
    else:
        if scope not in {"own", "both"}:
            raise GatewayError("own target requires own or both scope")
    return scope


@dataclass
class FederationGateway:
    own_reader: Callable[..., Any] | None = None
    main_reader: Callable[..., Any] | None = None

    def read(
        self,
        principal: Principal,
        tenant_id: str,
        requested: str = "own",
        *,
        target: str = "own",
        token: str = "",
        **kwargs: Any,
    ) -> Any:
        scope = resolve_gateway_scope(
            principal, tenant_id, requested, target=target, token=token,
        )
        reader = self.main_reader if target == "main" else self.own_reader
        if reader is None:
            raise GatewayError(f"reader is not configured for target {target}")
        return reader(tenant_id=tenant_id, scope=scope, **kwargs)
