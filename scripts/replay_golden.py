"""C-02 golden replay skeleton.

A snapshot is a JSON file:

  {
    "name": "evidence.search",
    "request": {"method": "POST", "path": "/api/evidence/search", "body": {...}},
    "status": 200,
    "response": {...}
  }

Replay sends the request and diffs the normalized response. Volatile fields are
ignored. No golden snapshots are committed until they are recorded from a real
run.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

VOLATILE = {"duration_ms", "latency_ms", "request_id", "trace_id", "elapsed_ms"}


def normalize(value):
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in value.items() if key not in VOLATILE}
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def diff(expected, actual, path: str = "$") -> list[str]:
    if type(expected) is not type(actual):
        return [f"{path}: type {type(expected).__name__} != {type(actual).__name__}"]
    if isinstance(expected, dict):
        errors = []
        for key in expected:
            if key not in actual:
                errors.append(f"{path}.{key}: missing")
            else:
                errors.extend(diff(expected[key], actual[key], f"{path}.{key}"))
        return errors
    if isinstance(expected, list):
        if len(expected) != len(actual):
            return [f"{path}: length {len(expected)} != {len(actual)}"]
        errors = []
        for index, item in enumerate(expected):
            errors.extend(diff(item, actual[index], f"{path}[{index}]"))
        return errors
    return [] if expected == actual else [f"{path}: {expected!r} != {actual!r}"]


def replay(snapshot: dict, base_url: str, cookie: str = "") -> list[str]:
    request = snapshot["request"]
    data = json.dumps(request.get("body")).encode() if request.get("body") is not None else None
    req = urllib.request.Request(
        base_url.rstrip("/") + request["path"],
        data=data,
        method=request.get("method", "GET"),
        headers={"Content-Type": "application/json", **({"Cookie": cookie} if cookie else {})},
    )
    with urllib.request.urlopen(req, timeout=120) as response:
        status = response.status
        body = json.loads(response.read() or b"{}")
    errors = []
    if status != snapshot.get("status"):
        errors.append(f"status: {snapshot.get('status')} != {status}")
    errors.extend(diff(normalize(snapshot.get("response", {})), normalize(body)))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument("--cookie", default="")
    args = parser.parse_args()
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    errors = replay(snapshot, args.base_url, args.cookie)
    print(f"{snapshot.get('name', args.snapshot)}: {'ok' if not errors else 'diff'}")
    for error in errors:
        print(f"  {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
