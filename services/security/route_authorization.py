"""Explicit route authorization metadata generated from the A0 inventory."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

POLICY_PATH = Path(__file__).with_name("route_authorization.json")
POLICY_SCHEMA = "scipal.route_authorization.v1"


def authorize_route(action: str, resource: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Attach explicit authorization metadata to a Flask view function."""

    def decorate(function: Callable[..., Any]) -> Callable[..., Any]:
        setattr(function, "__scipal_route_authorization__", (str(action), str(resource)))
        return function

    return decorate


@lru_cache(maxsize=1)
def _loaded_metadata() -> tuple[
    dict[tuple[str, str], tuple[str, str]],
    frozenset[tuple[str, str, str]],
]:
    data = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    if data.get("schema") != POLICY_SCHEMA:
        raise ValueError(f"unsupported route authorization schema: {data.get('schema')!r}")
    routes: dict[tuple[str, str], tuple[str, str]] = {}
    for item in data.get("routes", []):
        key = (str(item.get("method") or "").upper(), str(item.get("endpoint") or ""))
        if key in routes:
            raise ValueError(f"duplicate route authorization metadata: {key}")
        routes[key] = (str(item.get("action") or ""), str(item.get("resource") or ""))
    public = frozenset(
        (
            str(item.get("method") or "").upper(),
            str(item.get("endpoint") or ""),
            str(item.get("path") or ""),
        )
        for item in data.get("public_mutations", [])
    )
    return routes, public


def route_policy(
    method: str,
    endpoint: str,
    view_function: Callable[..., Any] | None = None,
) -> tuple[str, str] | None:
    """Return (action, resource), preferring explicit view decorator metadata."""
    if view_function is not None:
        decorated = getattr(view_function, "__scipal_route_authorization__", None)
        if decorated is not None:
            return str(decorated[0]), str(decorated[1])
    routes, _public = _loaded_metadata()
    return routes.get((method.upper(), endpoint))


def is_public_mutation(method: str, endpoint: str, path: str) -> bool:
    _routes, public = _loaded_metadata()
    return (method.upper(), endpoint, path) in public


def public_mutations() -> frozenset[tuple[str, str, str]]:
    _routes, public = _loaded_metadata()
    return public
