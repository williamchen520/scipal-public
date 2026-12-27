"""A3 route and service authorization enforcement."""

from __future__ import annotations

import logging
import os
import re

from flask import abort, current_app, request

from services.security.authorization import AuthorizationDenied, Decision, POLICY, authorize
from services.security.principal import (
    Principal,
    current,
    policy_principal,
    require_principal,
)
from services.security.policy_audit import POLICY_VERSION, record_policy_decision, rollout_mode
from services.security.route_authorization import (
    is_public_mutation,
    route_policy,
)

logger = logging.getLogger(__name__)

HIGH_RISK_RESOURCES = frozenset(
    {
        "bio", "papers_actions", "rag_control", "review_projects", "watch",
        "claims", "code_libraries", "protocols", "imports", "projects",
        "review_actions", "artifacts", "ledger", "tenancy", "experiments",
        "agent_tasks", "arbitration", "proposal_review", "ingest",
        "search_downloads", "evidence", "experiment_runs", "hypotheses",
        "libraries", "audit_queue", "guard", "reviews", "webhooks",
    }
)
MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def auth_required() -> bool:
    raw = os.environ.get("SCIPAL_AUTH_REQUIRED", "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def action_for(method: str, path: str) -> str:
    """Legacy helper retained for authorization inventory inspections."""
    text = f"{method} {path}".lower()
    parts = [token for token in re.split(r"[^a-z0-9]+", text) if token]
    tokens = set(parts)
    for keyword, action in (
        ("finalize", "finalize"),
        ("publish", "publish"),
        ("release", "release"),
        ("approve", "review"),
        ("review", "review"),
        ("import", "write"),
        ("upload", "write"),
        ("export", "export_data"),
        ("download", "export_data"),
        ("execute", "execute_run"),
        ("dispatch", "execute_run"),
        ("retry", "execute_run"),
        ("cancel", "write"),
        ("run", "execute_run"),
    ):
        if keyword in tokens:
            return action
    if parts and parts[-1] == "claim":
        return "execute_run"
    if method.upper() == "DELETE":
        return "write"
    return "write"


def _scope(principal: Principal) -> str:
    return f"workspace:{principal.workspace_id or 'ws_default'}"


def audit_denial(principal: Principal | None, action: str, resource: str, reason: str) -> None:
    try:
        from services.db.pg_pool import core_connection
        from services.governance.audit import append_audit, new_event

        workspace_id = getattr(principal, "workspace_id", "") or "ws_default"
        actor_id = getattr(principal, "user_id", "") or "anonymous"
        with core_connection() as pg:
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="security",
                aggregate_id=resource[:200],
                action="authorization_denied",
                result="denied",
                actor_id=actor_id,
                after={"action": action, "resource": resource},
                reason=reason,
                gate_status="denied",
                rule_id="enforcement",
                policy_version=POLICY_VERSION,
                metadata={"action": action, "resource": resource, "layer": "denial"},
            ))
            pg.commit()
    except Exception:  # noqa: BLE001 - denial must not become a server error
        logger.warning("failed to audit authorization denial", exc_info=True)


def require_service_authorization(action: str, resource: str | None = None):
    """Policy check for service-layer callers; disabled local mode remains local."""
    if not auth_required():
        return None
    principal = require_principal()
    scope = resource or _scope(principal)
    decision = authorize(policy_principal(principal), action, scope)
    record_policy_decision(
        layer="service",
        decision=decision,
        action=decision.action,
        resource=decision.resource,
        actor_id=principal.user_id,
        workspace_id=principal.workspace_id,
        audit=decision.allowed,
    )
    if not decision.allowed:
        audit_denial(principal, decision.action, decision.resource, decision.reason)
        if rollout_mode() == "shadow":
            logger.warning("authorization shadow deny: %s %s", decision.action, decision.resource)
            return decision
        raise AuthorizationDenied(decision)
    return decision


def enforce_request():
    """Enforce all mutating API routes by default with explicit metadata."""
    if not auth_required():
        return None
    method = request.method.upper()
    if method not in MUTATING or not request.path.startswith("/api/"):
        return None
    endpoint = request.endpoint or ""
    if not endpoint:
        return None
    if is_public_mutation(method, endpoint, request.path):
        return None
    principal = current()
    if principal is None:
        abort(401, description="principal required")
    policy = route_policy(
        method,
        endpoint,
        current_app.view_functions.get(endpoint),
    )
    if policy is None:
        decision = Decision(
            False,
            "unclassified_route",
            POLICY,
            principal.user_id,
            "write",
            str(request.url_rule or request.path),
        )
        record_policy_decision(
            layer="route",
            decision=decision,
            action="write",
            resource=decision.resource,
            actor_id=principal.user_id,
            workspace_id=principal.workspace_id,
            audit=decision.allowed,
            path=request.path,
        )
        if rollout_mode() == "shadow":
            logger.warning("authorization shadow deny: unclassified route %s", request.path)
            return None
        audit_denial(principal, "write", decision.resource, "unclassified_route")
        abort(403, description="authorization denied: unclassified_route")
    action, route_resource = policy
    decision = authorize(policy_principal(principal), action, _scope(principal))
    resource_label = f"{route_resource}:{request.url_rule or request.path}"
    record_policy_decision(
        layer="route",
        decision=decision,
        action=action,
        resource=resource_label,
        actor_id=principal.user_id,
        workspace_id=principal.workspace_id,
        audit=decision.allowed,
        path=request.path,
    )
    if not decision.allowed:
        audit_denial(principal, decision.action, resource_label, decision.reason)
        if rollout_mode() == "shadow":
            logger.warning("authorization shadow deny: %s %s", decision.action, decision.resource)
            return None
        abort(403, description=f"authorization denied: {decision.reason}")
    return None


def install_authorization_hook(app) -> None:
    @app.before_request
    def _authorization_gate():
        return enforce_request()
