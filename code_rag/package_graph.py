"""Static package-level graph for Code Intelligence (C1)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from code_rag.package_profile import PackageProfile, build_package_profile
from code_rag.parsers import (
    ParsedEdge, ParsedUnit, parse_nextflow, parse_python, parse_r, parse_rmd,
)
from code_rag.resolve import (
    FileInfo, build_imports, module_of, resolve_target,
)

GRAPH_SKIP_PARTS = {".git", "__pycache__", "node_modules", ".venv", "venv", "build", "dist"}


@dataclass(frozen=True)
class GraphNode:
    node_id: str
    kind: str
    name: str
    path: str
    start_line: int
    end_line: int
    snapshot_id: str = ""
    is_public: bool = False
    is_test: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id, "kind": self.kind, "name": self.name,
            "path": self.path, "start_line": self.start_line,
            "end_line": self.end_line, "snapshot_id": self.snapshot_id,
            "is_public": self.is_public, "is_test": self.is_test,
        }


@dataclass(frozen=True)
class GraphEdge:
    src: str
    dst: str
    relation: str
    source: str
    confidence: str
    path: str
    start_line: int
    snapshot_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "src": self.src, "dst": self.dst, "relation": self.relation,
            "source": self.source, "confidence": self.confidence,
            "path": self.path, "start_line": self.start_line,
            "snapshot_id": self.snapshot_id,
        }


@dataclass(frozen=True)
class PackageGraph:
    package_name: str
    version: str
    language: str
    snapshot_id: str
    commit: str
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
    public_api: tuple[dict[str, str], ...]
    tests: tuple[str, ...]
    profile_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "package_name": self.package_name, "version": self.version,
            "language": self.language, "snapshot_id": self.snapshot_id,
            "commit": self.commit, "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
            "public_api": list(self.public_api), "tests": list(self.tests),
            "profile_digest": self.profile_digest,
        }

    def _nodes_by_id(self) -> dict[str, GraphNode]:
        return {node.node_id: node for node in self.nodes}

    def _targets(self, name: str) -> set[str]:
        return {node.node_id for node in self.nodes if node.name == name}

    def _calls(self, name: str, outgoing: bool) -> list[dict[str, Any]]:
        targets = self._targets(name)
        nodes = self._nodes_by_id()
        result = []
        for edge in self.edges:
            if edge.relation != "calls":
                continue
            source_side = edge.src if outgoing else edge.dst
            target_side = edge.dst if outgoing else edge.src
            if source_side not in targets:
                continue
            node = nodes.get(target_side)
            if node is not None:
                result.append({"node": node.to_dict(), "edge": edge.to_dict()})
        return result

    def callers(self, name: str) -> list[dict[str, Any]]:
        return self._calls(name, outgoing=False)

    def callees(self, name: str) -> list[dict[str, Any]]:
        return self._calls(name, outgoing=True)

    def tests_for(self, name: str) -> list[str]:
        targets = self._targets(name)
        nodes = self._nodes_by_id()
        found = set()
        for edge in self.edges:
            if edge.relation != "calls" or edge.dst not in targets:
                continue
            node = nodes.get(edge.src)
            if node and (node.is_test or node.path in self.tests):
                found.add(node.path)
        return sorted(found)


def _is_test(path: str, tests: tuple[str, ...]) -> bool:
    return path in tests or any(
        path.startswith(item.rstrip("/") + "/") for item in tests if not item.endswith(".py")
    )


def _files(root: Path, suffixes: tuple[str, ...]) -> list[Path]:
    result = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        if any(part in GRAPH_SKIP_PARTS for part in path.relative_to(root).parts):
            continue
        result.append(path)
    return result


def build_package_graph(
    root: str | Path, *, language: str = "auto", snapshot_id: str = "",
    commit: str = "", parse_cache: Any = None,
) -> PackageGraph:
    root = Path(root).resolve()
    profile: PackageProfile = build_package_profile(
        root, language=language, snapshot_id=snapshot_id, commit=commit,
    )
    api_names = {item["name"] for item in profile.public_api}
    nodes: dict[str, GraphNode] = {}
    edges: dict[tuple[str, str, str], GraphEdge] = {}
    units: list[ParsedUnit] = []
    parser_edges: list[ParsedEdge] = []
    python_files: list[str] = []

    def add_parsed(items: list[ParsedUnit], links: list[ParsedEdge]) -> None:
        units.extend(items)
        parser_edges.extend(links)
        for item in items:
            if item.unit_type == "file" and item.file_path.endswith(".py"):
                python_files.append(item.file_path)
            nodes.setdefault(item.unit_id, GraphNode(
                node_id=item.unit_id, kind=item.unit_type, name=item.symbol_name,
                path=item.file_path, start_line=item.start_line,
                end_line=item.end_line, snapshot_id=snapshot_id,
                is_public=item.symbol_name in api_names,
                is_test=_is_test(item.file_path, profile.tests),
            ))

    for path in _files(root, (".py",)):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        add_parsed(*(
            parse_cache.parse("python", rel, text, parse_python)
            if parse_cache is not None else parse_python(text, rel)
        ))
    for path in _files(root, (".r",)):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        add_parsed(*(
            parse_cache.parse("r", rel, text, parse_r)
            if parse_cache is not None else parse_r(text, rel)
        ))
    for path in _files(root, (".rmd", ".qmd")):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        add_parsed(*(
            parse_cache.parse("rmd", rel, text, parse_rmd)
            if parse_cache is not None else parse_rmd(text, rel)
        ))
    for path in _files(root, (".nf",)):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        add_parsed(*(
            parse_cache.parse("nextflow", rel, text, parse_nextflow)
            if parse_cache is not None else parse_nextflow(text, rel)
        ))

    file_units = {item.file_path: item.unit_id for item in units if item.unit_type == "file"}
    for item in units:
        if not item.parent_unit_id:
            continue
        edges.setdefault((item.parent_unit_id, item.unit_id, "contains"), GraphEdge(
            item.parent_unit_id, item.unit_id, "contains", "parser", "high",
            item.file_path, item.start_line, snapshot_id,
        ))

    texts = {path: (root / path).read_text(encoding="utf-8", errors="ignore") for path in python_files}
    files = {path: FileInfo(path, text) for path, text in texts.items()}
    imports = build_imports(files)
    file_by_module = {module_of(path): path for path in python_files}
    for path, aliases in imports.items():
        source_id = file_units.get(path)
        if not source_id:
            continue
        for module, _symbol in aliases.values():
            target_path = file_by_module.get(module)
            target_id = file_units.get(target_path or "")
            if target_id and target_id != source_id:
                edges.setdefault((source_id, target_id, "imports"), GraphEdge(
                    source_id, target_id, "imports", "resolver", "high",
                    path, 1, snapshot_id,
                ))

    symbols_by_path: dict[str, dict[str, str]] = {}
    parent_by_unit = {item.unit_id: item.parent_unit_id for item in units if item.parent_unit_id}
    units_by_id = {item.unit_id: item for item in units}
    for item in units:
        if item.unit_type != "file":
            symbols_by_path.setdefault(item.file_path, {})[item.symbol_name] = item.unit_id
    class_ids = {item.unit_id for item in units if item.unit_type == "class"}
    class_methods: dict[str, dict[str, str]] = {}
    for item in units:
        if item.parent_unit_id in class_ids:
            class_methods.setdefault(item.parent_unit_id or "", {})[item.symbol_name] = item.unit_id
    for edge in parser_edges:
        if edge.relation != "calls" or not edge.dst_unit_id.startswith("unresolved:"):
            continue
        source = units_by_id.get(edge.src_unit_id)
        if source is None:
            continue
        hit = resolve_target(
            source_path=source.file_path, target=edge.dst_unit_id,
            imports=imports, file_by_module=file_by_module,
            symbols_by_path=symbols_by_path, source_unit_id=edge.src_unit_id,
            parent_by_unit=parent_by_unit, class_methods=class_methods,
        )
        if hit and hit[0] != edge.src_unit_id:
            edges.setdefault((edge.src_unit_id, hit[0], "calls"), GraphEdge(
                edge.src_unit_id, hit[0], "calls", "resolver", hit[1],
                source.file_path, source.start_line, snapshot_id,
            ))

    ordered_edges = tuple(sorted(edges.values(), key=lambda edge: (
        edge.src, edge.relation, edge.dst, edge.path,
    )))
    return PackageGraph(
        package_name=profile.package_name, version=profile.version,
        language=profile.language, snapshot_id=profile.snapshot_id,
        commit=profile.commit, nodes=tuple(nodes.values()),
        edges=ordered_edges, public_api=profile.public_api,
        tests=profile.tests, profile_digest=profile.profile_digest,
    )
