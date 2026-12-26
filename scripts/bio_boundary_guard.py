#!/usr/bin/env python3
"""Static boundary gate for Bio plugin and Bio runtime surfaces.

Bio plugins are evidence consumers. They may import only the bio SDK plus
stdlib and an explicit scientific-computing allowlist. Any import of core
SciPal modules, raw SQL against core tables, custom retry framework or direct
domain state call is a hard failure.

Bio runtime/agent/route/experiment modules are also scanned. They may import
core services, but must not bypass the Bio execution boundary with raw SQL
against core domain tables, custom retry/backoff helpers, or direct domain
state calls.

Comments are not inspected; AST means a commented-out import is still ignored,
while an executable import in dead code is still blocked.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIO = ROOT / "agent_plugins" / "bio"
CORE_GLOBS = (
    "services/runtime/bio_*.py",
    "services/runtime/scanpy_*.py",
    "services/agents/bio_*.py",
    "services/experiments/bio_*.py",
)
CORE_EXACT = (Path("routes") / "bio.py",)
SDK_PREFIX = "agent_plugins._sdk"
LOCAL_PREFIX = "agent_plugins.bio"
BLOCKED_PREFIXES = (
    "services",
    "routes",
    "mcp_server",
    "db",
    "domain",
    "deploy",
    "evidence_retrieval",
    "execution",
    "harness",
)
ALLOWED_THIRD_PARTY = {
    "numpy",
    "scipy",
    "pandas",
    "sklearn",
    "anndata",
    "scanpy",
    "h5py",
    "pyarrow",
    "pydantic",
}
FORBIDDEN_CALLS = {
    "transition",
    "ensure_case",
    "evaluate_subject",
    "accept_claim",
    "reject_claim",
    "promote_claim",
}
SQL_RE = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP)\b", re.I)
TABLE_RE = re.compile(r"\b(claims|arbitration|publication|harness)\b", re.I)
RAW_TABLE_RE = re.compile(r"\b(claim_cards|arbitration_cases|arbitration_feedbacks)\b", re.I)


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    code: str
    message: str


def _allowed_import(name: str) -> bool:
    if name in {SDK_PREFIX, LOCAL_PREFIX} or name.startswith(SDK_PREFIX + ".") or name.startswith(LOCAL_PREFIX + "."):
        return True
    top = name.split(".", 1)[0]
    return top in sys.stdlib_module_names or top in ALLOWED_THIRD_PARTY


def _check_import(node: ast.Import | ast.ImportFrom, path: str, out: list[Violation]) -> None:
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    else:
        if node.level:
            # A single-dot import stays inside agent_plugins.bio; deeper levels
            # can escape toward core packages.
            if node.level > 1:
                out.append(Violation(path, node.lineno, "BIO001", "relative import escapes bio plugin"))
            return
        names = [node.module or ""]
    for name in names:
        if not name:
            continue
        if name.startswith(BLOCKED_PREFIXES):
            out.append(Violation(path, node.lineno, "BIO002", f"blocked core import: {name}"))
        elif not _allowed_import(name):
            out.append(Violation(path, node.lineno, "BIO003", f"import not in bio allowlist: {name}"))


def _check_sql(node: ast.AST, path: str, out: list[Violation]) -> None:
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return
    text = node.value
    if SQL_RE.search(text) and (TABLE_RE.search(text) or RAW_TABLE_RE.search(text)):
        out.append(Violation(path, getattr(node, "lineno", 0), "BIO004", "raw SQL against core tables"))


def _check_retry(node: ast.AST, path: str, out: list[Violation]) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        decorators = getattr(node, "decorator_list", [])
        if any(
            isinstance(deco, ast.Call)
            and isinstance(deco.func, ast.Attribute)
            and deco.func.attr in {"route", "get", "post", "put", "delete", "patch"}
            for deco in decorators
        ):
            return
        name = node.name.lower()
        if "retry" in name or "backoff" in name:
            out.append(Violation(path, node.lineno, "BIO005", f"custom retry/backoff: {node.name}"))
        for deco in node.decorator_list:
            text = ast.unparse(deco).lower()
            if "retry" in text or "backoff" in text:
                out.append(Violation(path, node.lineno, "BIO005", f"custom retry decorator: {text}"))


def _check_call(node: ast.AST, path: str, out: list[Violation]) -> None:
    if not isinstance(node, ast.Call):
        return
    func = node.func
    name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
    if name in FORBIDDEN_CALLS:
        out.append(Violation(path, node.lineno, "BIO006", f"direct domain state call: {name}"))


def scan_file(path: Path, root: Path, *, core_surface: bool = False) -> list[Violation]:
    rel = path.relative_to(root).as_posix()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError as exc:
        return [Violation(rel, exc.lineno or 0, "BIO000", f"syntax error: {exc.msg}")]
    out: list[Violation] = []
    for node in ast.walk(tree):
        if not core_surface and isinstance(node, (ast.Import, ast.ImportFrom)):
            _check_import(node, rel, out)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            _check_retry(node, rel, out)
        elif isinstance(node, ast.Call):
            _check_call(node, rel, out)
        _check_sql(node, rel, out)
    return out


def scan_tree(root: Path = ROOT) -> list[Violation]:
    target = root / "agent_plugins" / "bio"
    if not target.exists():
        return [Violation("agent_plugins/bio", 0, "BIO010", "bio plugin directory missing")]
    violations: list[Violation] = []
    for path in sorted(target.rglob("*.py")):
        violations.extend(scan_file(path, root))
    core_paths: set[Path] = set()
    for pattern in CORE_GLOBS:
        core_paths.update(root.glob(pattern))
    for relative in CORE_EXACT:
        candidate = root / relative
        if candidate.exists():
            core_paths.add(candidate)
    for path in sorted(core_paths):
        violations.extend(scan_file(path, root, core_surface=True))
    return violations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    violations = scan_tree(Path(args.root).resolve())
    if args.json:
        print(json.dumps([asdict(item) for item in violations], ensure_ascii=False, indent=2))
    else:
        for item in violations:
            print(f"{item.path}:{item.line}: {item.code} {item.message}")
    if violations:
        print(f"bio boundary FAILED ({len(violations)} violation(s))")
        return 1
    print("bio boundary OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
