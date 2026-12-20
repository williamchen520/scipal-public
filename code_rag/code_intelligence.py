"""C2 read-only Code Intelligence tools and bounded context composer."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Iterable

from code_rag.architecture_diagnostics import ArchitectureDiagnosticsProvider
from code_rag.package_graph import GraphNode, PackageGraph, build_package_graph
from code_rag.package_profile import PackageProfile, build_package_profile

TOOLS = (
    "package_profile", "package_tree", "symbol_search", "symbol_context",
    "callers", "callees", "public_api", "test_map",
    "dependency_graph", "refactor_impact", "package_diff",
    "architecture_diagnostics",
)


def _tree(paths: Iterable[str]) -> dict[str, Any]:
    root: dict[str, Any] = {}
    for path in sorted(paths):
        node = root
        for part in path.split("/"):
            node = node.setdefault(part, {})
    return root


class CodeIntelligence:
    """Bounded, versioned evidence access for a model or agent provider."""

    def __init__(
        self, root: str | Path, *, language: str = "auto",
        snapshot_id: str = "", commit: str = "", parse_cache: Any = None,
        diagnostics: ArchitectureDiagnosticsProvider | None = None,
    ) -> None:
        self.root = Path(root).resolve()
        self.profile: PackageProfile = build_package_profile(
            self.root, language=language, snapshot_id=snapshot_id, commit=commit,
        )
        self.graph: PackageGraph = build_package_graph(
            self.root, language=language, snapshot_id=snapshot_id, commit=commit,
            parse_cache=parse_cache,
        )
        self.diagnostics = diagnostics

    def _meta(self) -> dict[str, Any]:
        return {
            "package_name": self.profile.package_name,
            "version": self.profile.version,
            "snapshot_id": self.profile.snapshot_id,
            "commit": self.profile.commit,
            "profile_digest": self.profile.profile_digest,
        }

    def tool_catalog(self) -> list[dict[str, str]]:
        return [
            {"name": name, "description": f"read-only Code Intelligence tool: {name}"}
            for name in TOOLS
        ]

    def package_profile(self) -> dict[str, Any]:
        return {**self._meta(), "tool": "package_profile", "profile": self.profile.to_dict()}

    def package_tree(self) -> dict[str, Any]:
        paths = sorted({node.path for node in self.graph.nodes if node.path})
        return {**self._meta(), "tool": "package_tree", "tree": _tree(paths), "files": len(paths)}

    def _node(self, node: GraphNode) -> dict[str, Any]:
        return {
            "node_id": node.node_id, "kind": node.kind, "name": node.name,
            "path": node.path, "start_line": node.start_line,
            "end_line": node.end_line, "is_public": node.is_public,
            "is_test": node.is_test, "snapshot_id": node.snapshot_id,
        }

    def _snippet(self, node: GraphNode, max_chars: int = 1200) -> dict[str, Any]:
        text = ""
        try:
            lines = (self.root / node.path).read_text(
                encoding="utf-8", errors="ignore",
            ).splitlines()
            text = "\n".join(lines[max(0, node.start_line - 1):node.end_line])
        except OSError:
            pass
        truncated = len(text) > max_chars
        return {"text": text[:max_chars], "truncated": truncated, "chars": min(len(text), max_chars)}

    def symbol_search(self, query: str, limit: int = 10) -> dict[str, Any]:
        needle = str(query or "").strip().lower()
        limit = max(1, min(int(limit), 20))
        hits = []
        for node in self.graph.nodes:
            if node.kind == "file":
                continue
            haystack = f"{node.name} {node.path}".lower()
            if needle and needle not in haystack:
                continue
            hits.append(node)
        hits.sort(key=lambda node: (node.name.lower() != needle, node.path, node.start_line))
        evidence = []
        for node in hits[:limit]:
            evidence.append({
                "node": self._node(node), "snippet": self._snippet(node),
                "snapshot_id": node.snapshot_id,
            })
        return {
            **self._meta(), "tool": "symbol_search", "query": query,
            "hits": evidence, "truncated": len(hits) > limit,
        }

    def symbol_context(
        self, symbol: str, max_neighbors: int = 10, max_chars: int = 2400,
    ) -> dict[str, Any]:
        max_neighbors = max(1, min(int(max_neighbors), 20))
        max_chars = max(200, int(max_chars))
        targets = [node for node in self.graph.nodes
                   if node.kind != "file" and node.name == symbol]
        if not targets:
            return {**self._meta(), "tool": "symbol_context", "symbol": symbol,
                    "found": False, "evidence": [], "truncated": False}
        evidence = []
        used = 0
        truncated = False
        seen: set[str] = set()
        for target in targets[:2]:
            node, snippet = target, self._snippet(target, max_chars)
            if used + len(snippet["text"]) > max_chars:
                truncated = True
                break
            evidence.append({"node": self._node(node), "snippet": snippet,
                             "relation": "target", "snapshot_id": node.snapshot_id})
            used += len(snippet["text"])
            neighbors = self.graph.callers(symbol)[:max_neighbors] + self.graph.callees(symbol)[:max_neighbors]
            for item in neighbors:
                if item["node"]["node_id"] in seen or item["node"]["node_id"] == node.node_id:
                    continue
                seen.add(item["node"]["node_id"])
                neighbor = next(
                    (candidate for candidate in self.graph.nodes
                     if candidate.node_id == item["node"]["node_id"]),
                    None,
                )
                if neighbor is None:
                    continue
                snippet = self._snippet(neighbor, max_chars)
                if used + len(snippet["text"]) > max_chars:
                    truncated = True
                    break
                evidence.append({
                    "node": self._node(neighbor), "snippet": snippet,
                    "relation": item["edge"]["relation"],
                    "snapshot_id": neighbor.snapshot_id,
                })
                used += len(snippet["text"])
            if truncated:
                break
        return {
            **self._meta(), "tool": "symbol_context", "symbol": symbol,
            "found": True, "evidence": evidence, "truncated": truncated,
        }

    def callers(self, symbol: str) -> dict[str, Any]:
        return {**self._meta(), "tool": "callers", "symbol": symbol,
                "callers": self.graph.callers(symbol)}

    def callees(self, symbol: str) -> dict[str, Any]:
        return {**self._meta(), "tool": "callees", "symbol": symbol,
                "callees": self.graph.callees(symbol)}

    def public_api(self) -> dict[str, Any]:
        return {**self._meta(), "tool": "public_api", "public_api": list(self.profile.public_api)}

    def test_map(self, symbol: str) -> dict[str, Any]:
        return {**self._meta(), "tool": "test_map", "symbol": symbol,
                "tests": self.graph.tests_for(symbol)}

    def dependency_graph(self) -> dict[str, Any]:
        imports = [
            edge.to_dict() for edge in self.graph.edges if edge.relation == "imports"
        ]
        return {**self._meta(), "tool": "dependency_graph",
                "dependencies": list(self.profile.dependencies), "imports": imports}

    def refactor_impact(self, symbol: str) -> dict[str, Any]:
        return {
            **self._meta(), "tool": "refactor_impact", "symbol": symbol,
            "callers": self.graph.callers(symbol),
            "tests": self.graph.tests_for(symbol),
            "public": any(item["name"] == symbol for item in self.profile.public_api),
        }

    def package_diff(self, other: "CodeIntelligence") -> dict[str, Any]:
        before = {item["name"] for item in self.profile.public_api}
        after = {item["name"] for item in other.profile.public_api}
        before_deps = {item["name"] for item in self.profile.dependencies}
        after_deps = {item["name"] for item in other.profile.dependencies}
        return {
            "tool": "package_diff", "before": self._meta(), "after": other._meta(),
            "public_api_added": sorted(after - before),
            "public_api_removed": sorted(before - after),
            "dependencies_added": sorted(after_deps - before_deps),
            "dependencies_removed": sorted(before_deps - after_deps),
            "version_changed": self.profile.version != other.profile.version,
        }

    def compose_context(
        self, symbols: Iterable[str], budget_tokens: int = 800,
        max_chars: int = 3000,
    ) -> dict[str, Any]:
        budget_chars = max(200, int(budget_tokens) * 4)
        budget_chars = min(budget_chars, int(max_chars))
        used = 0
        evidence = []
        truncated = False
        for symbol in list(symbols)[:10]:
            result = self.symbol_context(symbol, max_chars=budget_chars)
            for item in result["evidence"]:
                text = item["snippet"]["text"]
                if used + len(text) > budget_chars:
                    truncated = True
                    break
                evidence.append({
                    "symbol": symbol, **item,
                    "evidence_id": f"{self.profile.snapshot_id}:{item['node']['node_id']}",
                })
                used += len(text)
            if truncated:
                break
        return {
            **self._meta(), "tool": "context_bundle",
            "budget_tokens": budget_tokens, "budget_chars": budget_chars,
            "used_chars": used, "used_tokens_est": math.ceil(used / 4),
            "evidence": evidence, "truncated": truncated,
        }

    def architecture_diagnostics(
        self, *, scope: str = "package", baseline: bool = True, top_k: int = 10,
    ) -> dict[str, Any]:
        limit = max(1, min(int(top_k), 20))
        if self.diagnostics is None:
            return {
                **self._meta(), "tool": "architecture_diagnostics",
                "available": False, "reason": "diagnostics_not_configured",
            }
        result = self.diagnostics.architecture_diagnostics(
            snapshot_id=self.profile.snapshot_id, commit=self.profile.commit,
            scope=scope, baseline=baseline, top_k=limit,
        )
        return {**self._meta(), **result, "tool": "architecture_diagnostics"}

    def invoke(self, tool: str, **kwargs: Any) -> dict[str, Any]:
        if tool not in TOOLS or not hasattr(self, tool):
            raise ValueError(f"unknown Code Intelligence tool: {tool}")
        return getattr(self, tool)(**kwargs)
