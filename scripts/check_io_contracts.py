"""C-01 minimal I/O contract checker.

Checks that contract/io/*.json declare a known route and a response field set.
It does not execute consumers; that is the next C-01 layer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IO_DIR = Path("contract/io")
REQUIRED = ("schema_version", "id", "producer", "endpoint", "required_response", "consumers")


def load_contracts(root: Path) -> list[dict]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((root / IO_DIR).glob("*.json"))
    ]


def route_keys(root: Path) -> set[tuple[str, str]]:
    data = json.loads((root / "docs/architecture/generated/route-flow.json").read_text(encoding="utf-8"))
    return {(route.get("method", ""), route.get("rule", "")) for route in data.get("routes", [])}


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    routes = route_keys(root)
    seen: set[str] = set()
    for contract in load_contracts(root):
        for key in REQUIRED:
            if key not in contract:
                errors.append(f"{contract.get('id', '?')}: missing {key}")
        contract_id = str(contract.get("id") or "")
        if contract_id in seen:
            errors.append(f"duplicate id: {contract_id}")
        seen.add(contract_id)
        endpoint = contract.get("endpoint") or {}
        key = (str(endpoint.get("method") or ""), str(endpoint.get("rule") or ""))
        if key not in routes:
            errors.append(f"{contract_id}: route not found {key[0]} {key[1]}")
        if not contract.get("required_response"):
            errors.append(f"{contract_id}: required_response is empty")
        if not contract.get("consumers"):
            errors.append(f"{contract_id}: consumers is empty")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    errors = validate(ROOT)
    if args.check:
        for error in errors:
            print(error)
        print(f"contracts: {len(load_contracts(ROOT))} errors={len(errors)}")
        return 1 if errors else 0
    print(json.dumps(load_contracts(ROOT), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
