#!/usr/bin/env python3
"""T7 conservative affected-test selection for a PR fast path.

If any changed path cannot be mapped to an existing test by direct import or
test-file relationship, the selector falls back to the full default suite.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _paths(base: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-500:])
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _module_for(path: str) -> str | None:
    if not path.endswith(".py"):
        return None
    module = path[:-3].replace("/", ".")
    if module.endswith(".__init__"):
        module = module[: -len(".__init__")]
    return module


def _test_imports(test_path: Path) -> set[str]:
    tree = ast.parse(test_path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if base:
                modules.add(base)
            for alias in node.names:
                if base:
                    modules.add(f"{base}.{alias.name}")
    return modules


def _matches(imported: set[str], changed: str) -> bool:
    for module in imported:
        if module == changed or module.startswith(changed + ".") or changed.startswith(module + "."):
            return True
    return False


def select(files: list[str], tests: list[Path]) -> dict:
    changed = [path for path in files if path]
    if not changed:
        return {"selected": [], "fallback": False, "reason": "no changed files", "files": []}
    if all(path.startswith("docs/") or path.endswith(".md") for path in changed):
        return {"selected": [], "fallback": False, "reason": "docs only", "files": changed}
    selected: set[str] = set()
    unresolved: list[str] = []
    imports_cache: dict[str, set[str]] = {}
    for path in changed:
        if path.startswith("tests/") and path.endswith(".py") and Path(path).stem.startswith("test_"):
            selected.add(Path(path).stem)
            continue
        module = _module_for(path)
        if module is None:
            unresolved.append(path)
            continue
        matched = False
        for test in tests:
            name = test.stem
            if name not in imports_cache:
                imports_cache[name] = _test_imports(test)
            imported = imports_cache[name]
            if _matches(imported, module):
                selected.add(name)
                matched = True
        if not matched:
            unresolved.append(path)
    fallback = bool(unresolved)
    return {
        "selected": sorted(selected),
        "fallback": fallback,
        "reason": "unmapped changed paths" if fallback else "direct import/test match",
        "unresolved": unresolved,
        "files": changed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/dev")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    files = _paths(args.base)
    tests = sorted((ROOT / "tests").glob("test_*.py"))
    result = select(files, tests)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"SELECTED {len(result['selected'])} tests")
        for name in result["selected"]:
            print(f"  {name}")
        if result["fallback"]:
            print("FALLBACK full suite")
            for path in result.get("unresolved", []):
                print(f"  unresolved: {path}")
        else:
            print(f"REASON {result['reason']}")
    if args.run:
        if result["fallback"]:
            command = [sys.executable, str(ROOT / "scripts" / "run_tests.py"), "--suite", "unit"]
        elif result["selected"]:
            command = [
                sys.executable,
                str(ROOT / "scripts" / "run_tests.py"),
                "--suite",
                "unit",
                "--modules",
                ",".join(result["selected"]),
            ]
        else:
            print("No affected tests; nothing to run.")
            return 0
        return subprocess.run(command, cwd=ROOT).returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
