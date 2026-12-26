"""E10 on-demand permission dimensions with deterministic conflict precedence.

The legacy RBAC/ACL/approval/actor-policy checks remain authoritative. This
module adds composable business dimensions (data access, compute, network and
file write) whose deny decisions cannot be upgraded by an allow claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

DIMENSION_LEVELS: dict[str, tuple[str, ...]] = {
    "data_access": ("none", "metadata", "schema", "approved", "raw"),
    "compute": ("none", "sandbox", "local", "hpc", "device"),
    "network": ("none", "allowlist", "egress"),
    "file_write": ("none", "workspace", "tmp", "outside"),
}

# All deny sources outrank all allow sources. Within a side, specificity wins.
SOURCE_PRECEDENCE: tuple[str, ...] = (
    "explicit_deny",
    "human_approval_deny",
    "object_acl_deny",
    "tenant_policy_deny",
    "agent_policy_deny",
    "role_deny",
    "explicit_allow",
    "human_approval_allow",
    "object_acl_allow",
    "tenant_policy_allow",
    "role_allow",
    "agent_policy_allow",
)
PRECEDENCE_INDEX = {source: index for index, source in enumerate(SOURCE_PRECEDENCE)}


class PermissionDimensionError(ValueError):
    def __init__(self, message: str, code: str = "permission_dimension_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class DimensionClaim:
    dimension: str
    effect: str
    source: str
    level: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        if self.dimension not in DIMENSION_LEVELS:
            raise PermissionDimensionError(
                f"unknown permission dimension: {self.dimension!r}", "unknown_dimension",
            )
        if self.effect not in {"allow", "deny"}:
            raise PermissionDimensionError(
                f"invalid dimension effect: {self.effect!r}", "invalid_effect",
            )
        if self.source not in PRECEDENCE_INDEX:
            raise PermissionDimensionError(
                f"invalid dimension source: {self.source!r}", "invalid_source",
            )
        if self.level and self.level not in DIMENSION_LEVELS[self.dimension]:
            raise PermissionDimensionError(
                f"invalid level for {self.dimension}: {self.level!r}", "invalid_level",
            )

    def as_dict(self) -> dict[str, Any]:
        return {
            "dimension": self.dimension,
            "effect": self.effect,
            "source": self.source,
            "level": self.level,
            "reason": self.reason,
        }


def _precedence(claim: DimensionClaim) -> int:
    return PRECEDENCE_INDEX[claim.source]


def resolve_dimensions(claims: Iterable[DimensionClaim]) -> dict[str, dict[str, Any]]:
    """Resolve each dimension; a deny beats allow and missing means default-deny."""
    grouped: dict[str, list[DimensionClaim]] = {name: [] for name in DIMENSION_LEVELS}
    for claim in claims:
        grouped.setdefault(claim.dimension, []).append(claim)
    resolved: dict[str, dict[str, Any]] = {}
    for dimension in DIMENSION_LEVELS:
        candidates = grouped.get(dimension) or []
        if not candidates:
            resolved[dimension] = {
                "allowed": False,
                "effect": "deny",
                "source": "default_deny",
                "level": "none",
                "reason": "no dimension decision supplied",
                "conflict": False,
            }
            continue
        winner = min(candidates, key=_precedence)
        has_conflict = any(item.effect != winner.effect for item in candidates)
        resolved[dimension] = {
            "allowed": winner.effect == "allow",
            "effect": winner.effect,
            "source": winner.source,
            "level": winner.level or "none",
            "reason": winner.reason,
            "conflict": has_conflict,
        }
    return resolved


def authorize_dimensions(
    claims: Iterable[DimensionClaim],
    *,
    required: Iterable[str] | None = None,
    base_allowed: bool = True,
    action: str = "",
) -> dict[str, Any]:
    """Authorize a request only when every required dimension allows it."""
    required_dimensions = tuple(required or ())
    unknown = [name for name in required_dimensions if name not in DIMENSION_LEVELS]
    if unknown:
        raise PermissionDimensionError(
            "unknown required permission dimension: " + ", ".join(unknown),
            "unknown_dimension",
        )
    resolved = resolve_dimensions(claims)
    checked = required_dimensions or tuple(DIMENSION_LEVELS)
    denied = [name for name in checked if not resolved[name]["allowed"]]
    allowed = bool(base_allowed and not denied)
    return {
        "allowed": allowed,
        "action": str(action or ""),
        "base_allowed": bool(base_allowed),
        "required": list(required_dimensions),
        "dimensions": {name: resolved[name] for name in checked},
        "denied_dimensions": denied,
        "reason": "allowed" if allowed else (
            "base_authorization_denied" if not base_allowed else "permission_dimension_denied"
        ),
    }


def authorize_actor_dimensions(
    principal,
    action: str,
    claims: Iterable[DimensionClaim],
    *,
    required: Iterable[str] | None = None,
    stage: str = "",
    tool_id: str = "",
    approval_id: str = "",
) -> dict[str, Any]:
    """Compose legacy actor authorization with E10 dimension checks."""
    from services.security.agent_authorization import authorize_actor_action

    base = authorize_actor_action(
        principal, action, stage=stage, tool_id=tool_id, approval_id=approval_id,
    )
    decision = authorize_dimensions(
        claims, required=required, base_allowed=bool(base.get("allowed")), action=action,
    )
    return {
        **decision,
        "actor_kind": base.get("actor_kind", ""),
        "base_reason": base.get("reason", ""),
        "requires_human": bool(base.get("requires_human", False)),
    }
