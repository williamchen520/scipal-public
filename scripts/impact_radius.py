"""C-04 impact radius: reverse-walk the generated static graphs.

This is intentionally a *navigation* tool, not a proof of completeness.
The graphs are static AST snapshots; dynamic dispatch is unresolved.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
GRAPH_DIR = ROOT / "docs/architecture/generated"


def module_for_path(path: str) -> str:
    normalized = path.replace("\\", "/").lstrip("./")
    if not normalized.endswith(".py"):
        return ""
    module = normalized[:-3].replace("/", ".")
    if module.endswith(".__init__"):
        module = module[: -len(".__init__")]
    return module


def reverse_reach(edges: Iterable[dict], seeds: Iterable[str]) -> set[str]:
    reverse: dict[str, set[str]] = {}
    for edge in edges:
        src = str(edge.get("from") or "")
        dst = str(edge.get("to") or "")
        if src and dst:
            reverse.setdefault(dst, set()).add(src)
    seen = {seed for seed in seeds if seed}
    queue = list(seen)
    while queue:
        current = queue.pop()
        for parent in reverse.get(current, ()):
            if parent not in seen:
                seen.add(parent)
                queue.append(parent)
    return seen


def affected_routes(routes: Iterable[dict], modules: set[str]) -> list[dict]:
    found = []
    for route in routes:
        source = str(route.get("source_module") or "")
        services = set(route.get("service_modules") or [])
        if source in modules or services & modules:
            found.append(route)
    return found


def affected_tests(root: Path, modules: set[str]) -> list[str]:
    tokens = {part for module in modules for part in module.split(".") if len(part) >= 4}
    tests = root / "tests"
    if not tests.is_dir():
        return []
    hits = []
    for path in sorted(tests.glob("test_*.py")):
        name = path.stem.lower()
        if any(token.lower() in name for token in tokens):
            hits.append(path.relative_to(root).as_posix())
    return hits


def build(root: Path, files: list[str]) -> dict:
    graph = root / "docs/architecture/generated"
    imports = json.loads((graph / "import-map.json").read_text(encoding="utf-8"))
    routes_doc = json.loads((graph / "route-flow.json").read_text(encoding="utf-8"))
    seeds = {module_for_path(path) for path in files}
    modules = reverse_reach(imports.get("edges", []), seeds)
    routes = affected_routes(routes_doc.get("routes", []), modules)
    tables = sorted({table for route in routes for table in (route.get("tables") or [])})
    return {
        "files": files,
        "seeds": sorted(seed for seed in seeds if seed),
        "modules": sorted(modules),
        "routes": routes,
        "tables": tables,
        "tests": affected_tests(root, modules),
        "limits": [
            "Static AST imports only; dynamic dispatch is unresolved.",
            "Route/table mapping is best-effort; use as a checklist, not a proof.",
        ],
    }


def render(result: dict) -> str:
    lines = ["# Impact radius", ""]
    lines.append("## Seeds")
    lines.extend(f"- `{seed}`" for seed in result["seeds"])
    lines += ["", "## Affected modules"]
    lines.extend(f"- `{module}`" for module in result["modules"][:100])
    lines += ["", "## Affected routes"]
    for route in result["routes"]:
        lines.append(f"- `{route.get('method', '')} {route.get('rule', '')}`")
    lines += ["", "## Tables"]
    lines.extend(f"- `{table}`" for table in result["tables"])
    lines += ["", "## Tests to rerun"]
    lines.extend(f"- `{test}`" for test in result["tests"])
    lines += ["", "## Limits", *[f"- {item}" for item in result["limits"]]]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", nargs="+", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = build(ROOT, args.files)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
