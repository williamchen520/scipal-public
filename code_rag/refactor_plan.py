"""C3 deterministic RefactorPlan v0 (plan only; never writes code)."""
from __future__ import annotations

from typing import Any, Iterable

from code_rag.bio_rules import evaluate_bio_rules
from code_rag.code_intelligence import CodeIntelligence

OPERATIONS = {"split", "move", "rename", "delete"}


def _is_test(path: str, tests: tuple[str, ...]) -> bool:
    return path in tests or any(
        path.startswith(item.rstrip("/") + "/") for item in tests if not item.endswith(".py")
    )


def _entrypoint_changes(tools: CodeIntelligence, source: str) -> list[dict[str, str]]:
    module = source.replace("\\", "/")
    if module.startswith("src/"):
        module = module[4:]
    module = module.removesuffix(".py").replace("/", ".")
    changes = []
    for item in tools.profile.entrypoints:
        target = str(item.get("target") or "")
        if module and module in target:
            changes.append({
                "kind": "entrypoint", "name": str(item.get("name") or ""),
                "action": "update_target", "old": target,
                "reason": f"module {source} changed",
            })
    return changes


def _plan(
    tools: CodeIntelligence, operation: str, *, source: str = "", target: str = "",
    symbols: Iterable[str] = (), parts: dict[str, Iterable[str]] | None = None,
) -> dict[str, Any]:
    nodes = list(tools.graph.nodes)
    tests = tools.profile.tests
    parts = {
        str(path): sorted({str(name) for name in names if str(name)})
        for path, names in (parts or {}).items()
    }
    symbols = sorted({str(name) for name in symbols if str(name)})
    if operation == "split":
        if not source or not parts:
            raise ValueError("split requires source and parts")
        symbols = sorted({name for names in parts.values() for name in names})
        symbols = symbols or sorted({
            node.name for node in nodes
            if node.path == source and node.kind != "file"
        })
    elif operation == "move":
        if not source or not target:
            raise ValueError("move requires source and target")
        symbols = symbols or sorted({
            node.name for node in nodes
            if node.path == source and node.kind != "file"
        })
    elif operation == "rename":
        if not source or not target:
            raise ValueError("rename requires source and target")
        symbols = [source]
    elif operation == "delete":
        if not source:
            raise ValueError("delete requires source")
        if not symbols:
            symbols = sorted({
                node.name for node in nodes
                if node.path == source and node.kind != "file"
            })
    else:
        raise ValueError(f"unsupported operation: {operation}")

    symbol_nodes = [node for node in nodes if node.name in symbols and node.kind != "file"]
    callers = [item for name in symbols for item in tools.graph.callers(name)]
    impacted_tests = {path for name in symbols for path in tools.graph.tests_for(name)}
    import_edges = [
        edge for edge in tools.graph.edges
        if edge.relation == "imports" and any(
            node.node_id == edge.dst and node.path == source for node in nodes
        )
    ]
    importers = sorted({
        node.path for edge in import_edges for node in nodes
        if node.node_id == edge.src and node.path
    })
    for edge in import_edges:
        source_node = next((node for node in nodes if node.node_id == edge.src), None)
        if source_node and (source_node.is_test or _is_test(source_node.path, tests)):
            impacted_tests.add(source_node.path)

    affected = sorted(set(importers) | {
        item["node"]["path"] for item in callers if item["node"].get("path")
    } | impacted_tests)
    steps = [
        {"action": "prepare", "detail": f"snapshot {tools.profile.snapshot_id}"},
        {"action": "transform", "detail": operation},
        {"action": "rewrite_imports", "detail": "update affected imports"},
        {"action": "run_tests", "detail": "run impacted tests and sandbox"},
    ]
    import_rewrites = []
    shim: dict[str, Any] | None = None
    if operation == "split":
        import_rewrites = [
            {"from": source, "to": path, "symbols": names}
            for path, names in sorted(parts.items())
        ]
        shim = {"path": source, "exports": symbols, "from": parts}
    elif operation == "move":
        import_rewrites = [{"from": source, "to": target, "symbols": symbols}]
        shim = {"path": source, "from_path": target, "exports": symbols}
    elif operation == "rename":
        shim = {"kind": "symbol_alias", "old": source, "new": target}
    risks = []
    if any(item["node"]["path"] not in affected for item in callers):
        risks.append("caller outside affected files")
    if not impacted_tests:
        risks.append("no test evidence for changed symbols")
    rule_eval = evaluate_bio_rules(tools.profile)
    return {
        "operation": operation, "status": "planned",
        "source": source, "target": target if operation != "split" else "",
        "symbols": symbols, "parts": parts,
        "steps": steps, "affected_files": affected,
        "import_rewrites": import_rewrites,
        "manifest_changes": _entrypoint_changes(tools, source),
        "shim": shim, "tests": sorted(impacted_tests), "risks": risks,
        "requires_approval": True, "writes_production": False,
        "snapshot_id": tools.profile.snapshot_id,
        "commit": tools.profile.commit, "version": tools.profile.version,
        "profile_digest": tools.profile.profile_digest,
        "evidence": [{"node": node.to_dict(), "symbol": node.name}
                     for node in symbol_nodes[:20]],
        "rule_gate": {
            "status": rule_eval["status"], "blocking": rule_eval["blocking"],
        },
        "rules": rule_eval["rules"],
    }


def build_refactor_plan(
    tools: CodeIntelligence, operation: str, *, source: str = "", target: str = "",
    symbols: Iterable[str] = (), parts: dict[str, Iterable[str]] | None = None,
) -> dict[str, Any]:
    operation = str(operation or "").strip().lower()
    if operation not in OPERATIONS:
        raise ValueError(f"unsupported operation: {operation}")
    return _plan(tools, operation, source=source, target=target, symbols=symbols, parts=parts)
