#!/usr/bin/env python3
"""Build a runtime map from JSONL boundary traces.

Inputs:
  logs/codegraph/runtime.jsonl        route/tool events
  docs/architecture/generated/route-flow.json
  docs/architecture/generated/binding-map.json
Output:
  logs/codegraph/runtime-map.{json,md}

This is observational evidence, not a complete call graph.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return float(ordered[idx])


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _events(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def aggregate(
    events: list[dict[str, Any]],
    flow: dict[str, Any],
    bindings: dict[str, Any],
) -> dict[str, Any]:
    routes = {str(row.get("rule")): row for row in flow.get("routes") or []}
    route_stats: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    tool_stats: dict[str, list[dict[str, Any]]] = defaultdict(list)
    span_stats: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    trace_routes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    trace_spans: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        kind = str(event.get("kind") or "")
        trace_id = str(event.get("trace_id") or "").strip()
        if kind == "route":
            route_stats[(str(event.get("route")), str(event.get("method")))].append(event)
            if trace_id:
                trace_routes[trace_id].append(event)
        elif kind == "tool":
            tool_stats[str(event.get("route") or event.get("tool"))].append(event)
        elif kind in {"service", "db"}:
            span_stats[(kind, str(event.get("name")))].append(event)
            if trace_id:
                trace_spans[trace_id].append(event)

    edge_counts: dict[tuple[str, str, str, str, str], int] = defaultdict(int)
    for trace_id, trace_route_rows in trace_routes.items():
        spans = trace_spans.get(trace_id, [])
        for route in trace_route_rows:
            for span in spans:
                attributes = span.get("attributes") or {}
                edge_counts[(
                    str(route.get("route") or ""),
                    str(route.get("method") or ""),
                    str(span.get("kind") or ""),
                    str(span.get("name") or ""),
                    str(attributes.get("operation") or ""),
                )] += 1
    runtime_calls = []
    for (rule, method, kind, name, operation), count in sorted(edge_counts.items()):
        target: dict[str, Any] = {"kind": kind, "name": name}
        if operation:
            target["operation"] = operation
        runtime_calls.append({
            "from": {"kind": "route", "rule": rule, "method": method},
            "to": target,
            "relation": "runtime_call",
            "observed_count": count,
        })

    route_rows = []
    for (rule, method), rows in sorted(route_stats.items()):
        durations = [float(r.get("duration_ms") or 0) for r in rows]
        flow_row = routes.get(rule, {})
        route_rows.append(
            {
                "rule": rule,
                "method": method,
                "observed": len(rows),
                "errors": sum(1 for r in rows if int(r.get("status") or 0) >= 500),
                "p50_ms": round(median(durations), 3),
                "p95_ms": round(_p95(durations), 3),
                "services": flow_row.get("service_modules") or [],
                "static_confidence": flow_row.get("confidence") or "unmapped",
            }
        )
    tool_rows = []
    for tool, rows in sorted(tool_stats.items()):
        durations = [float(r.get("duration_ms") or 0) for r in rows]
        tool_rows.append(
            {
                "tool": tool,
                "observed": len(rows),
                "errors": sum(1 for r in rows if int(r.get("status") or 0) >= 500),
                "p50_ms": round(median(durations), 3),
                "p95_ms": round(_p95(durations), 3),
            }
        )
    span_rows = []
    for (kind, name), rows in sorted(span_stats.items()):
        durations = [float(r.get("duration_ms") or 0) for r in rows]
        span_rows.append(
            {
                "kind": kind,
                "name": name,
                "observed": len(rows),
                "errors": sum(1 for r in rows if r.get("status") == "error"),
                "p50_ms": round(median(durations), 3),
                "p95_ms": round(_p95(durations), 3),
            }
        )
    observed_routes = {row["rule"] for row in route_rows}
    unobserved = [
        row for row in flow.get("routes") or [] if str(row.get("rule")) not in observed_routes
    ]
    return {
        "_generated": {
            "do_not_edit": True,
            "generated_by": "scripts/build_runtime_map.py",
            "source": "JSONL boundary traces + route-flow + binding-map",
            "events": len(events),
        },
        "routes": route_rows,
        "tools": tool_rows,
        "spans": span_rows,
        "runtime_calls": runtime_calls,
        "stats": {
            "events": len(events),
            "routes_observed": len(route_rows),
            "routes_static": len(flow.get("routes") or []),
            "routes_unobserved": len(unobserved),
            "tools_observed": len(tool_rows),
            "service_db_spans": len(span_rows),
            "runtime_calls": len(runtime_calls),
            "static_bindings": (bindings.get("stats") or {}).get("bindings", 0),
        },
        "unobserved_route_sample": [
            {"rule": row.get("rule"), "method": row.get("method"), "source_module": row.get("source_module")}
            for row in unobserved[:50]
        ],
        "limits": [
            "Only observed boundary events; absence is not proof of no call.",
            "Route-to-service edges are static route-flow candidates.",
            "Tool path matching is not yet joined to binding symbols.",
        ],
    }


def render_md(model: dict[str, Any]) -> str:
    lines = [
        "# Runtime Map (boundary observations)",
        "",
        "> Generated by `scripts/build_runtime_map.py`; do not edit.",
        "> Observed HTTP/tool boundary events only. Not a full call graph.",
        "",
        "## Snapshot",
        "",
        "```text",
        f"events:            {model['stats']['events']}",
        f"routes observed:   {model['stats']['routes_observed']}",
        f"routes unobserved: {model['stats']['routes_unobserved']}",
        f"tools observed:    {model['stats']['tools_observed']}",
        "```",
        "",
        "## Routes",
        "",
        "| method | rule | observed | errors | p50 ms | p95 ms | services |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in model["routes"][:60]:
        services = "<br>".join(f"`{s}`" for s in row["services"][:3])
        lines.append(
            f"| {row['method']} | `{row['rule']}` | {row['observed']} | {row['errors']} | "
            f"{row['p50_ms']} | {row['p95_ms']} | {services} |"
        )
    lines += ["", "## Tools", "", "| tool | observed | errors | p50 ms | p95 ms |", "|---|---|---|---|---|"]
    for row in model["tools"][:40]:
        lines.append(f"| `{row['tool']}` | {row['observed']} | {row['errors']} | {row['p50_ms']} | {row['p95_ms']} |")
    lines += ["", "## Service / DB spans", "", "| kind | name | observed | errors | p50 ms | p95 ms |", "|---|---|---|---|---|---|"]
    for row in model.get("spans", [])[:40]:
        lines.append(f"| {row['kind']} | `{row['name']}` | {row['observed']} | {row['errors']} | {row['p50_ms']} | {row['p95_ms']} |")
    lines += ["", "## Runtime calls", "", "| from | to | relation | observed |", "|---|---|---|---|"]
    for row in model.get("runtime_calls", [])[:80]:
        source = f"{row['from']['method']} `{row['from']['rule']}`"
        target = f"{row['to']['kind']} `{row['to']['name']}`"
        if row["to"].get("operation"):
            target += f" ({row['to']['operation']})"
        lines.append(f"| {source} | {target} | {row['relation']} | {row['observed_count']} |")
    lines += ["", "## Limits", ""]
    for limit in model["limits"]:
        lines.append(f"- {limit}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", default=str(ROOT / "logs" / "codegraph" / "runtime.jsonl"))
    parser.add_argument("--out-dir", default=str(ROOT / "logs" / "codegraph"))
    args = parser.parse_args()
    trace = Path(args.trace)
    flow = _read_json(ROOT / "docs" / "architecture" / "generated" / "route-flow.json", {})
    bindings = _read_json(ROOT / "docs" / "architecture" / "generated" / "binding-map.json", {})
    model = aggregate(_events(trace), flow, bindings)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "runtime-map.json").write_text(json.dumps(model, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    (out / "runtime-map.md").write_text(render_md(model), encoding="utf-8", newline="\n")
    print(json.dumps(model["stats"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
