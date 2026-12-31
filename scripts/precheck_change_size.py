#!/usr/bin/env python3
"""PRE-002 v2 change-risk preflight.

Counts effective added/modified lines from a git diff:
  - additions only (a modified line appears as an addition)
  - blank lines excluded
  - single-line comments excluded

Size is informational: >=300 SIZE_WARN, >=1000 SIZE_LARGE. Line count alone
never blocks. Risk classes and test-integrity findings require human approval.
The legacy v1 rollback switch was retired after the V33.97 release.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
WARN_LINES = 300
BLOCK_LINES = 500
LARGE_LINES = 1000
STOCK_HIGH_LINES = 200
DEFAULT_POLICY = "v2"
COMMENT_PREFIXES = ("#", "//", "--", "/*", "<!--")
CODE_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".sql", ".sh", ".ps1", ".html", ".css"}
SKIP_MARKER = re.compile(
    r"pytest\.mark\.(?:skip|skipif|xfail)\b"
    r"|pytest\.(?:skip|xfail)\s*\("
    r"|@(?:unittest\.)?skip(?:If|Unless)?\b"
    r"|unittest\.skip(?:If|Unless)?\b"
    r"|\b(?:skip_if|skip_on_\w+|skip)\s*\("
    r"|\bxfail\s*\("
)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def effective_line(line: str) -> bool:
    text = line.rstrip("\n")
    stripped = text.strip()
    if not stripped:
        return False
    return not any(stripped.startswith(prefix) for prefix in COMMENT_PREFIXES)


def count_added(text: str) -> int:
    total = 0
    for line in text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if effective_line(line[1:]):
            total += 1
    return total


def changed_paths(
    base: str | None,
    *,
    strict: bool = False,
    head: str | None = None,
) -> list[str]:
    args = ["diff", "--name-only"]
    if base:
        args.append(f"{base}...{head or 'HEAD'}")
    else:
        args.append("--cached")
    result = git(*args)
    if strict and result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git diff failed")
    return sorted({
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip()
    })


def is_fixture_or_vendor_path(rel: str) -> bool:
    """Return true for pinned fixture snapshots and vendored source trees.

    These lines are real repository bytes but are not day-to-day review cost;
    keep them in a separate report bucket without changing risk approval.
    """
    parts = [
        part.lower()
        for part in str(rel or "").replace("\\", "/").split("/")
        if part
    ]
    if any(part in {"vendor", "third_party", "third-party"} for part in parts):
        return True
    for index, part in enumerate(parts):
        if part == "fixtures":
            return any(
                candidate in {"snapshots", "snapshot"}
                for candidate in parts[index + 1:]
            )
    return False


def file_added(rel: str, base: str | None, head: str | None = None) -> int:
    args = ["diff", "--unified=0", "--no-color"]
    if base:
        args.append(f"{base}...{head or 'HEAD'}")
    else:
        args.append("--cached")
    args += ["--", rel]
    return count_added(git(*args).stdout)


def stock_test_contract(rel: str, base: str | None = None) -> list[str]:
    path = ROOT / rel
    if path.suffix != ".py" or not path.exists():
        return []
    from scripts.precheck_stock_module import added_in_base, is_added, module_name, test_imports, tracked_in_head

    if is_added(path) or added_in_base(path, base) or not tracked_in_head(path):
        return []
    mod = module_name(path)
    return test_imports(mod) if mod else []


def _git_file(ref: str, path: str) -> str:
    spec = f":{path}" if ref == ":" else f"{ref}:{path}"
    result = git("show", spec)
    return result.stdout if result.returncode == 0 else ""


def _added_lines(path: str, base: str | None, head: str | None = None) -> list[str]:
    args = ["diff", "--unified=0", "--no-color"]
    if base:
        args.append(f"{base}...{head or 'HEAD'}")
    else:
        args.append("--cached")
    args += ["--", path]
    lines: list[str] = []
    for line in git(*args).stdout.splitlines():
        if line.startswith("+++") or not line.startswith("+"):
            continue
        lines.append(line[1:])
    return lines


def _test_units(path: str, text: str) -> set[str]:
    if not text:
        return set()
    suffix = Path(path).suffix.lower()
    if suffix == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return set()
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == "test" or node.name.startswith("test_"):
                    names.add(node.name)
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                names.add("class:" + node.name)
        return names
    if suffix in {".r", ".rmd", ".qmd"}:
        return set(re.findall(r"\btest_that\s*\(\s*['\"]([^'\"]+)", text))
    if suffix == ".nf":
        return set(re.findall(r"\b(?:process|workflow)\s+([A-Za-z_][A-Za-z0-9_]*)", text))
    if suffix in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}:
        return set(re.findall(r"\b(?:test|it)\s*\(\s*['\"]([^'\"]+)", text))
    return set()


def _assertion_count(path: str, text: str) -> int:
    if not text:
        return 0
    suffix = Path(path).suffix.lower()
    if suffix == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return 0
        count = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                count += 1
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Attribute) and func.attr.startswith("assert"):
                    count += 1
        return count
    if suffix in {".r", ".rmd", ".qmd"}:
        return len(re.findall(r"\bexpect_[A-Za-z0-9_]+\s*\(", text))
    if suffix in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}:
        return len(re.findall(r"\bexpect\s*\(", text))
    return sum(
        1 for line in text.splitlines()
        if re.search(r"\bassert\b", line, re.IGNORECASE)
    )


def _is_skip_marker(line: str) -> bool:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "--", "/*", "<!--")):
        return False
    return bool(SKIP_MARKER.search(stripped))


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def _python_skip_counts(text: str) -> Counter[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return Counter()
    names: Counter[str] = Counter()

    def is_skip_name(name: str) -> bool:
        return (
            name.endswith(("pytest.mark.skip", "pytest.mark.skipif", "pytest.mark.xfail"))
            or name.endswith((".mark.skip", ".mark.skipif", ".mark.xfail"))
            or name in {
                "pytest.skip", "pytest.xfail", "skip", "skipif", "skipIf",
                "skipUnless", "unittest.skip", "unittest.skipIf",
                "unittest.skipUnless",
            }
        )

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _dotted_name(node.func)
            if is_skip_name(name):
                names[name] += 1
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call):
                continue
            name = _dotted_name(decorator)
            if is_skip_name(name):
                names[name] += 1
    return names


def _skip_added(
    path: str,
    old: str,
    new: str,
    base: str | None,
    head: str | None = None,
) -> list[dict[str, object]]:
    if Path(path).suffix.lower() == ".py":
        before = _python_skip_counts(old)
        after = _python_skip_counts(new)
        findings: list[dict[str, object]] = []
        for name, count in sorted(after.items()):
            for _ in range(max(0, count - before.get(name, 0))):
                findings.append({
                    "kind": "skip_added",
                    "path": path,
                    "text": name,
                })
        return findings
    return [
        {"kind": "skip_added", "path": path, "text": line.strip()}
        for line in _added_lines(path, base, head)
        if _is_skip_marker(line)
    ]


def test_integrity(
    paths: list[str],
    base: str | None = None,
    head: str | None = None,
) -> list[dict[str, object]]:
    """Report deterministic test weakening signals without enforcing them yet."""
    from scripts.classify_changes import is_test_path

    old_ref = base or "HEAD"
    new_ref = head or ("HEAD" if base else ":")
    findings: list[dict[str, object]] = []
    for path in sorted(path for path in paths if is_test_path(path)):
        old = _git_file(old_ref, path)
        new = _git_file(new_ref, path)
        if old and not new:
            findings.append({"kind": "test_file_removed", "path": path})
            continue
        if not old and not new:
            continue
        old_units = _test_units(path, old)
        new_units = _test_units(path, new)
        for name in sorted(old_units - new_units):
            findings.append({
                "kind": "test_unit_removed",
                "path": path,
                "unit": name,
            })
        old_asserts = _assertion_count(path, old)
        new_asserts = _assertion_count(path, new)
        if old_asserts > new_asserts:
            findings.append({
                "kind": "assertions_removed",
                "path": path,
                "removed": old_asserts - new_asserts,
                "added": new_asserts,
            })
        findings.extend(_skip_added(path, old, new, base, head))
    return sorted(
        findings,
        key=lambda item: (
            str(item["kind"]),
            str(item["path"]),
            str(item.get("unit") or item.get("text") or ""),
        ),
    )


def build_v2_report(
    base: str | None = None,
    *,
    head: str | None = None,
) -> dict[str, object]:
    """Build the deterministic PRE-002 v2 report."""
    from scripts.classify_changes import changed_modules, classify_risk, is_test_path

    paths = changed_paths(base, strict=True, head=head)
    code_paths = [path for path in paths if Path(path).suffix in CODE_SUFFIXES]
    rows = []
    total = 0
    raw_total = 0
    test_effective = 0
    fixture_total = 0
    fixture_test_effective = 0
    fixture_paths: list[str] = []
    for rel in code_paths:
        added = file_added(rel, base, head)
        if added == 0:
            continue
        test_file = is_test_path(rel)
        fixture = is_fixture_or_vendor_path(rel)
        raw_total += added
        if fixture:
            fixture_total += added
            fixture_paths.append(rel)
            if test_file:
                fixture_test_effective += added
        else:
            if test_file:
                test_effective += added
            total += added
        high = (
            False
            if head or fixture
            else added >= STOCK_HIGH_LINES and bool(stock_test_contract(rel, base))
        )
        rows.append({
            "path": rel,
            "added": added,
            "high": high,
            "fixture": fixture,
        })
    rows.sort(key=lambda row: row["path"])
    risk = classify_risk(paths)
    classes = list(risk["classes"])
    integrity = test_integrity(paths, base, head)
    # Self-approval via environment variables is intentionally ignored: human
    # review is only honoured when CI maps a human-controlled PR label.
    approval_source = (
        "github_label"
        if os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("SCIPAL_HUMAN_APPROVAL_LABEL") == "1"
        else ""
    )
    approval_required = bool(classes or integrity)
    risk_level = "REVIEW_REQUIRED" if approval_required else "NONE"
    if total >= LARGE_LINES:
        size_level = "SIZE_LARGE"
    elif total >= WARN_LINES:
        size_level = "SIZE_WARN"
    else:
        size_level = "NORMAL"
    if approval_required:
        decision = "BLOCK" if not approval_source else "PASS"
    elif size_level != "NORMAL":
        decision = "WARN"
    else:
        decision = "PASS"
    legacy_level = (
        "BLOCK" if raw_total >= BLOCK_LINES
        else "WARN" if raw_total >= WARN_LINES
        else "NORMAL"
    )
    return {
        "policy_version": "pre002-v2",
        "scope": "base" if base else "staged",
        "report_only": True,
        "size_level": size_level,
        "risk_level": risk_level,
        "size": {
            "total_effective": total,
            "source_effective": total - test_effective,
            "test_effective": test_effective,
            "raw_effective": raw_total,
            "fixture_effective": fixture_total,
            "fixture_source_effective": fixture_total - fixture_test_effective,
            "fixture_test_effective": fixture_test_effective,
            "changed_files": len(paths),
            "changed_modules": changed_modules(paths),
            "test_files_changed": [
                path for path in paths if is_test_path(path)
            ],
            "fixture_files_changed": sorted(fixture_paths),
        },
        "risk": {
            "classes": classes,
            "matches": risk["matches"],
            "test_integrity": integrity,
            "approval_required": approval_required,
            "approval_source": approval_source,
        },
        "decision": decision,
        "legacy_v1": {
            "level": legacy_level,
            "warn_lines": WARN_LINES,
            "block_lines": BLOCK_LINES,
            "stock_high_lines": STOCK_HIGH_LINES,
            "files": rows,
        },
    }


def print_v2_report(report: dict[str, object]) -> None:
    size = report["size"]
    risk = report["risk"]
    assert isinstance(size, dict)
    assert isinstance(risk, dict)
    print("===== PRE-002 v2 risk report =====")
    print(f"policy_version={report['policy_version']}")
    print(f"scope={report['scope']}")
    print(f"size_level={report['size_level']}")
    print(f"total_effective={size['total_effective']}")
    print(f"source_effective={size['source_effective']}")
    print(f"test_effective={size['test_effective']}")
    print(f"raw_effective={size['raw_effective']}")
    print(f"fixture_effective={size['fixture_effective']}")
    print(f"fixture_source_effective={size['fixture_source_effective']}")
    print(f"fixture_test_effective={size['fixture_test_effective']}")
    print(f"changed_modules={','.join(size['changed_modules'])}")
    print(f"risk_level={report['risk_level']}")
    print(f"risk_classes={','.join(risk['classes'])}")
    print(f"approval_required={str(risk['approval_required']).lower()}")
    print(f"approval_source={risk['approval_source']}")
    print(f"decision={report['decision']}")
    print(f"report_only={str(report['report_only']).lower()}")
    for match in risk["matches"][:20]:
        print(f"{match['class']} | {match['path']} | {match['pattern']}")
    for item in risk["test_integrity"][:20]:
        detail = item.get("unit") or item.get("text") or ""
        print(f"TEST_INTEGRITY | {item['kind']} | {item['path']} | {detail}")
    if report["report_only"]:
        print("REPORT_ONLY: v2 output does not enforce blocking in this stage")
    else:
        print("ENFORCED: high-risk decision BLOCK requires approval")


def v2_exit_code(report: dict[str, object], enforce: bool) -> int:
    if enforce and report.get("decision") == "BLOCK":
        return 1
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true", help="check staged changes (default)")
    parser.add_argument("--base", default="", help="check base...HEAD diff (CI)")
    parser.add_argument(
        "--policy", choices=("v2",), default=DEFAULT_POLICY,
        help="PRE-002 policy; only v2 is supported (legacy v1 retired)",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit the v2 report as JSON",
    )
    parser.add_argument(
        "--enforce-risk", action="store_true",
        help="turn a v2 BLOCK decision into exit code 1",
    )
    parser.add_argument(
        "--head", default="",
        help="replay a historical commit with --base (v2 only)",
    )
    args = parser.parse_args()
    if args.head and not args.base:
        parser.error("--head requires --base")
    report = build_v2_report(args.base or None, head=args.head or None)
    report["report_only"] = not args.enforce_risk
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_v2_report(report)
    return v2_exit_code(report, args.enforce_risk)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"GATE_INTERNAL_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
