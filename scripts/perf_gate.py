#!/usr/bin/env python3
"""P95 gate for frozen SciPal latency baselines.

The health profile is a CI gate. The retrieval profile is diagnostic until the
model, DB snapshot, and host are frozen; it is intentionally not a gate.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = ROOT / "eval" / "baselines" / "core_p95.json"


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    index = max(0, int(len(ordered) * pct) - 1)
    return ordered[index]


def auth_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("SCIPAL_API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    internal = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
    if internal:
        headers["X-SCIPAL-Internal-Token"] = internal
    return headers


def call(base_url: str, profile: dict, query: str | None) -> float:
    path = profile["path"]
    url = base_url.rstrip("/") + path
    if profile["method"] == "GET":
        request = urllib.request.Request(url, headers=auth_headers(), method="GET")
    else:
        body = json.dumps({"query": query, "top_k": int(profile.get("top_k", 10))}).encode()
        request = urllib.request.Request(url, data=body, headers=auth_headers(), method="POST")
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=120) as response:
        response.read()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
    return (time.perf_counter() - started) * 1000


def run_profile(profile_name: str, profile: dict, base_url: str) -> dict:
    queries = profile.get("queries") or [None]
    # Warmup is deliberately excluded from the samples.
    try:
        call(base_url, profile, queries[0])
    except Exception as exc:
        return {"profile": profile_name, "ok": False, "error": f"warmup failed: {exc}"}

    times: list[float] = []
    for index in range(int(profile.get("samples", 1))):
        query = queries[index % len(queries)]
        try:
            times.append(call(base_url, profile, query))
        except Exception as exc:
            return {"profile": profile_name, "ok": False, "error": str(exc), "samples": len(times)}
    p95 = percentile(times, 0.95)
    target = float(profile["p95_ms"])
    gate = bool(profile.get("gate", False))
    ok = (not gate) or p95 <= target
    return {
        "profile": profile_name,
        "ok": ok,
        "gate": gate,
        "n": len(times),
        "p50_ms": round(statistics.median(times), 1),
        "p95_ms": round(p95, 1),
        "target_p95_ms": target,
        "error": None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="health")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--base-url", default=os.environ.get("SCIPAL_PERF_BASE_URL", "http://127.0.0.1:5000"))
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    profiles = baseline.get("profiles", {})
    if args.profile not in profiles:
        print(f"perf-gate: unknown profile {args.profile}", file=sys.stderr)
        return 2
    result = run_profile(args.profile, profiles[args.profile], args.base_url)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8", newline="\n")
    if not result.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
