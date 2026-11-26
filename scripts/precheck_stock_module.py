#!/usr/bin/env python3
"""Graded preflight guard for overwriting stock modules with test contracts.

Deterministic metadata only:
  - is the file tracked in HEAD?
  - do tests import the module?
  - what fraction of the original file does the diff delete?

Risk tiers:
  GREEN   new file / no meaningful deletion
  YELLOW  stock file without tests, or tiny incremental deletion
  ORANGE  stock + tests, 20%-79% of original deleted: review/block by default
  RED     stock + tests, >=80% deleted: full overwrite, blocked by default

The blocking level is policy, not model judgment:
  SCIPAL_PRECHECK_FAIL_LEVEL=orange|red|yellow|green
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_DIR = ROOT / "tests"
SENTINEL = ROOT / ".git" / "SCIPAL_OVERWRITE_ALLOW"
REFACTOR_NOTE = re.compile(r"^docs/(?:refactor|重构)-.*\.md$")
INCREMENTAL_MAX_RATIO = 0.2
FULL_OVERWRITE_RATIO = 0.8
TIERS = {"green": 0, "yellow": 1, "orange": 2, "red": 3}
DEFAULT_FAIL_LEVEL = "orange"


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def tracked_in_head(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    result = git("ls-tree", "--name-only", "HEAD", "--", rel)
    return result.returncode == 0 and bool(result.stdout.strip())


def is_added(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    status = git("status", "--porcelain", "--untracked-files=all", "--", rel).stdout
    return status.startswith("??") or status.startswith("A ")


def added_in_base(path: Path, base: str | None) -> bool:
    if not base:
        return False
    rel = path.relative_to(ROOT).as_posix()
    out = git("diff", "--name-status", f"{base}...HEAD", "--", rel).stdout
    return any(line.startswith("A\t") for line in out.splitlines())


def module_name(path: Path) -> str | None:
    rel = path.relative_to(ROOT)
    if rel.suffix != ".py":
        return None
    parts = list(rel.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def test_imports(module: str) -> list[str]:
    """Return test files that import module or a direct child module."""
    if not TEST_DIR.exists():
        return []
    found: list[str] = []
    for test_file in sorted(TEST_DIR.rglob("*.py")):
        try:
            tree = ast.parse(test_file.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                names = [base] + [f"{base}.{alias.name}" if base else alias.name for alias in node.names]
            if any(name == module or name.startswith(module + ".") for name in names):
                found.append(test_file.relative_to(ROOT).as_posix())
                break
    return found


def allow_note(mode: str, base: str) -> str:
    if mode == "base" and base:
        names = git("diff", "--name-only", f"{base}...HEAD").stdout.splitlines()
    else:
        names = git("diff", "--cached", "--name-only").stdout.splitlines()
    for rel in [line.strip() for line in names if line.strip()]:
        if REFACTOR_NOTE.match(rel):
            text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
            if "[OVERWRITE_ALLOW]" in text:
                return rel
    return ""


def numstat(path: Path, base: str | None) -> tuple[int, int]:
    rel = path.relative_to(ROOT).as_posix()
    args = ["diff", "--numstat"]
    if base:
        args.append(f"{base}...HEAD")
    else:
        args.append("--cached")
    args += ["--", rel]
    out = git(*args).stdout.strip().splitlines()
    if not out:
        return 0, 0
    parts = out[0].split("\t")
    if len(parts) < 2 or parts[0] == "-" or parts[1] == "-":
        return 0, 0
    return int(parts[0]), int(parts[1])


def original_lines(path: Path) -> int:
    rel = path.relative_to(ROOT).as_posix()
    result = git("show", f"HEAD:{rel}")
    return len(result.stdout.splitlines()) if result.returncode == 0 else 0


def deletion_ratio(path: Path, base: str | None) -> float:
    _added, deleted = numstat(path, base)
    total = original_lines(path)
    return (deleted / total) if total else 0.0


def classify(path: Path, base: str | None, *, mode: str) -> dict:
    if not path.exists() or path.suffix != ".py":
        return {"path": path, "tier": "skip", "message": "not a Python file", "tests": [], "ratio": 0.0}
    if is_added(path) or added_in_base(path, base) or not tracked_in_head(path):
        return {"path": path, "tier": "green", "message": "new file", "tests": [], "ratio": 0.0}
    mod = module_name(path)
    tests = test_imports(mod) if mod else []
    if not tests:
        return {
            "path": path,
            "tier": "yellow",
            "message": "stock file without test contract (warning only)",
            "tests": [],
            "ratio": 0.0,
        }
    if mode == "prewrite":
        return {
            "path": path,
            "tier": "orange",
            "message": "pre-write review: stock module has tests; run --staged after editing",
            "tests": tests,
            "ratio": 0.0,
        }
    ratio = deletion_ratio(path, base)
    if ratio < INCREMENTAL_MAX_RATIO:
        return {
            "path": path,
            "tier": "green" if ratio == 0 else "yellow",
            "message": "incremental diff; test contract preserved",
            "tests": tests,
            "ratio": ratio,
        }
    if ratio < FULL_OVERWRITE_RATIO:
        return {
            "path": path,
            "tier": "orange",
            "message": "partial rewrite of tested stock module; review required",
            "tests": tests,
            "ratio": ratio,
        }
    return {
        "path": path,
        "tier": "red",
        "message": "full overwrite of tested stock module",
        "tests": tests,
        "ratio": ratio,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true", help="check staged changes (default)")
    parser.add_argument("--base", default="", help="check base...HEAD diff")
    parser.add_argument("--files", nargs="*", help="check explicit files before writing")
    parser.add_argument(
        "--fail-level",
        choices=sorted(TIERS),
        default=os.environ.get("SCIPAL_PRECHECK_FAIL_LEVEL", DEFAULT_FAIL_LEVEL).lower(),
        help="minimum tier that fails the gate (default: red)",
    )
    args = parser.parse_args()

    if args.files:
        files = [ROOT / item for item in args.files]
        mode = "prewrite"
    elif args.base:
        names = git("diff", "--name-only", f"{args.base}...HEAD").stdout.splitlines()
        files = [ROOT / name for name in names if name.strip()]
        mode = "base"
    else:
        names = git("diff", "--cached", "--name-only").stdout.splitlines()
        files = [ROOT / name for name in names if name.strip()]
        mode = "staged"

    print("===== stock module precheck =====")
    print(f"policy: fail_level={args.fail_level}")
    blocked: list[dict] = []
    for path in files:
        result = classify(path, args.base or None, mode=mode)
        ratio = f"{result['ratio']:.0%}" if result["ratio"] else "-"
        print(
            f"{result['path'].relative_to(ROOT).as_posix()} | "
            f"{result['tier'].upper()} | deleted={ratio} | {result['message']}"
        )
        if result["tests"]:
            print(f"  tests: {', '.join(result['tests'])}")
        if result["tier"] in TIERS and TIERS[result["tier"]] >= TIERS[args.fail_level]:
            blocked.append(result)

    # Pre-write is advisory: the human/agent must still stage and pass the hard gate.
    if mode == "prewrite":
        print("PREWRITE_REVIEW: no write performed; run --staged after editing" if blocked else "PREWRITE_OK")
        return 0

    if blocked:
        note = allow_note(mode, args.base)
        allow_env = os.environ.get("SCIPAL_OVERWRITE_ALLOW") == "1"
        if mode == "base" and note:
            allow_env = True
        if allow_env and note:
            SENTINEL.write_text("1\n", encoding="utf-8")
            print(f"OVERWRITE_ALLOW accepted via {note}; commit message must contain [OVERWRITE_ALLOW]")
            return 0
        print(f"\nBLOCKED at fail_level={args.fail_level}.")
        print("1) Incremental extension keeps existing functions/interfaces.")
        print("2) Partial rewrite: use --fail-level orange for a stricter review gate.")
        print("3) Full overwrite: stage docs/refactor-<topic>.md containing [OVERWRITE_ALLOW],")
        print("   then run SCIPAL_OVERWRITE_ALLOW=1 git commit ... [OVERWRITE_ALLOW].")
        return 1

    print("PRECHECK_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"GATE_INTERNAL_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
