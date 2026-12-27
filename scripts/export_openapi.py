#!/usr/bin/env python3
"""Export a route-level OpenAPI 3.1 document from the generated route catalog."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ROUTES = ROOT / "docs/architecture/generated/routes.json"
OUTPUT = ROOT / "docs/api/openapi.json"
PATH_PARAM = re.compile(r"<(?:(?:[^:>]+):)?([^>]+)>")


def _path(rule: str) -> str:
    return PATH_PARAM.sub(r"{\1}", str(rule or "/"))


def build_openapi(routes: list[dict[str, Any]]) -> dict[str, Any]:
    paths: dict[str, dict[str, Any]] = {}
    for item in routes:
        rule = _path(str(item.get("rule") or "/"))
        method = str(item.get("method") or "GET").lower()
        operation_id = f"{item.get('endpoint') or 'operation'}_{method}"
        operation = {
            "operationId": operation_id,
            "tags": [str(item.get("blueprint") or "")],
            "summary": str(item.get("endpoint") or ""),
            "responses": {"200": {"description": "OK"}},
        }
        parameters = re.findall(r"\{([^}]+)\}", rule)
        if parameters:
            operation["parameters"] = [
                {
                    "name": name,
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                }
                for name in parameters
            ]
        paths.setdefault(rule, {})[method] = operation
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "SciPal API",
            "version": "route-inventory",
            "description": "Generated from docs/architecture/generated/routes.json; request schemas are route-specific.",
        },
        "paths": paths,
        "x-scipal-route-count": len(routes),
    }


def render() -> str:
    routes = json.loads(ROUTES.read_text(encoding="utf-8"))["routes"]
    return json.dumps(build_openapi(routes), ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    content = render()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != content:
            print("OPENAPI_STALE run: python scripts/export_openapi.py --write", file=__import__("sys").stderr)
            return 1
        print("OPENAPI_OK")
        return 0
    if args.write:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding="utf-8")
        print(f"wrote {OUTPUT}")
        return 0
    print(content, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
