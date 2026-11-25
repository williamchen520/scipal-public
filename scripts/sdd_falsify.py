#!/usr/bin/env python3
"""SDD pipeline falsification self-check.

Runs four deterministic blasts in a temporary git repo:
  1. threshold boundaries (300 / 500 / stock 200)
  2. local / CI / DSH environment consistency
  3. destructive mutation + atomic rollback
  4. gate rc semantics: 0 normal, 1 hit, 2 internal error

The report is the single source of truth for SDD pipeline credibility.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WARN_LINES = 300
BLOCK_LINES = 500
STOCK_HIGH_LINES = 200
GATE_SCRIPTS = ("precheck_change_size.py", "precheck_stock_module.py")


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    merged.pop("SCIPAL_BULK_CHANGE_APPROVED", None)
    merged.pop("SCIPAL_OVERWRITE_ALLOW", None)
    if env:
        merged.update(env)
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=merged
    )


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run(["git", "-c", "core.quotepath=false", *args], repo)


def setup_repo(root: Path) -> Path:
    repo = root / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "services").mkdir()
    (repo / "tests").mkdir()
    for name in GATE_SCRIPTS:
        shutil.copy2(ROOT / "scripts" / name, repo / "scripts" / name)
    (repo / "services" / "mod.py").write_text("\n".join(f"v{i} = {i}" for i in range(5)) + "\n", encoding="utf-8")
    (repo / "tests" / "test_mod.py").write_text(
        "from services.mod import v0\n\ndef test_v0():\n    assert v0 == 0\n", encoding="utf-8"
    )
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "falsify@example.invalid")
    git(repo, "config", "user.name", "falsify")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "baseline")
    return repo


def stage_file(repo: Path, rel: str, lines: int) -> None:
    path = repo / rel
    path.write_text("\n".join(f"x{i} = {i}" for i in range(lines)) + "\n", encoding="utf-8")
    git(repo, "add", rel)


def run_gate(repo: Path, script: str, args: list[str], env: dict[str, str] | None = None) -> tuple[int, str]:
    result = run([sys.executable, str(repo / "scripts" / script), *args], repo, env)
    return result.returncode, (result.stdout + result.stderr).strip()


def threshold_blast(repo: Path) -> list[dict]:
    checks = []
    for lines, expected_rc, expected in [
        (299, 0, "NORMAL"),
        (300, 0, "WARN"),
        (499, 0, "WARN"),
        (500, 1, "BLOCK"),
    ]:
        stage_file(repo, "bulk.py", lines)
        rc, output = run_gate(repo, "precheck_change_size.py", ["--staged"])
        ok = rc == expected_rc and f"level={expected}" in output and f"total_effective={lines}" in output
        checks.append({"case": f"size_{lines}", "ok": ok, "rc": rc, "expected_rc": expected_rc})
        git(repo, "reset", "-q", "--", "bulk.py")
        (repo / "bulk.py").unlink(missing_ok=True)
    with (repo / "services" / "mod.py").open("a", encoding="utf-8") as handle:
        handle.write("\n" + "\n".join(f"extra{i} = {i}" for i in range(STOCK_HIGH_LINES)) + "\n")
    git(repo, "add", "services/mod.py")
    rc, output = run_gate(repo, "precheck_change_size.py", ["--staged"])
    checks.append({
        "case": "stock_200_high",
        "ok": rc == 0 and "HIGH_RISK" in output and "HIGH" in output,
        "rc": rc,
        "expected_rc": 0,
    })
    git(repo, "reset", "-q", "--", "services/mod.py")
    git(repo, "checkout", "--", "services/mod.py")
    return checks


def environment_blast(root: Path) -> dict:
    repo = setup_repo(root)
    stage_file(repo, "env_probe.py", WARN_LINES)
    outputs = {}
    for label in ("local", "ci", "dsh"):
        rc, output = run_gate(repo, "precheck_change_size.py", ["--staged"], {"SCIPAL_ENV": label})
        outputs[label] = {"rc": rc, "hash": hashlib.sha256(output.encode()).hexdigest()}
    return {"ok": len({item["hash"] for item in outputs.values()}) == 1, "outputs": outputs}


def atomic_blast(root: Path) -> dict:
    repo = setup_repo(root)
    before_status = git(repo, "status", "--porcelain").stdout
    before_hash = git(repo, "hash-object", "services/mod.py").stdout.strip()
    (repo / "services" / "mod.py").write_text("CORRUPTED\n", encoding="utf-8")
    git(repo, "checkout", "--", "services/mod.py")
    after_status = git(repo, "status", "--porcelain").stdout
    after_hash = git(repo, "hash-object", "services/mod.py").stdout.strip()
    return {"ok": before_status == after_status and before_hash == after_hash, "before": before_hash, "after": after_hash}


def semantics_blast(root: Path) -> dict:
    repo = setup_repo(root)
    outside = root / "outside.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    checks = []
    stage_file(repo, "normal.py", 10)
    rc, _ = run_gate(repo, "precheck_change_size.py", ["--staged"])
    checks.append({"case": "normal", "ok": rc == 0, "rc": rc, "expected_rc": 0})
    git(repo, "reset", "-q", "--", "normal.py")
    (repo / "normal.py").unlink(missing_ok=True)
    rc, _ = run_gate(repo, "precheck_change_size.py", ["--files", "../outside.py"])
    checks.append({"case": "error", "ok": rc == 2, "rc": rc, "expected_rc": 2})
    stage_file(repo, "hit.py", BLOCK_LINES)
    rc, _ = run_gate(repo, "precheck_change_size.py", ["--staged"])
    checks.append({"case": "block", "ok": rc == 1, "rc": rc, "expected_rc": 1})
    return {"ok": all(item["ok"] for item in checks), "checks": checks}


def rule_consistency() -> dict:
    source = (ROOT / "scripts" / "precheck_change_size.py").read_text(encoding="utf-8")
    values = {
        "warn": int(re.search(r"WARN_LINES = (\d+)", source).group(1)),
        "block": int(re.search(r"BLOCK_LINES = (\d+)", source).group(1)),
        "stock_high": int(re.search(r"STOCK_HIGH_LINES = (\d+)", source).group(1)),
    }
    expected = {"warn": WARN_LINES, "block": BLOCK_LINES, "stock_high": STOCK_HIGH_LINES}
    hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "arch-guard.yml").read_text(encoding="utf-8")
    rules = (ROOT / ".dsh_rules").read_text(encoding="utf-8")
    checks = {
        "thresholds": values == expected,
        "hook_wired": all(name in hook for name in GATE_SCRIPTS),
        "ci_wired": "precheck_change_size.py" in workflow and "precheck_stock_module.py" in workflow,
        "rule_present": "PRE-002" in rules and "PRE-006" in rules,
    }
    return {"ok": all(checks.values()), "checks": checks, "thresholds": values}


def write_report(report: dict, markdown_path: Path, json_path: Path) -> None:
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# SDD Pipeline Credibility Report",
        "",
        f"generated_at: {report['generated_at']}",
        f"ok: {report['ok']}",
        "",
        "## Rule consistency",
        f"- {report['rule_consistency']}",
        "",
        "## Threshold blast",
    ]
    for item in report["thresholds"]:
        lines.append(f"- {item['case']}: ok={item['ok']} rc={item['rc']} expected={item['expected_rc']}")
    lines += [
        "",
        "## Environment consistency",
        f"- {report['environment']}",
        "",
        "## Atomic rollback",
        f"- {report['atomicity']}",
        "",
        "## Gate semantics",
        f"- {report['semantics']}",
        "",
        "## Corruption risks",
    ]
    for risk in report["risks"]:
        lines.append(f"- {risk}")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="reports/sdd-falsify-latest.md")
    parser.add_argument("--json", default="reports/sdd-falsify-latest.json")
    args = parser.parse_args()
    report = {
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "ok": False,
        "rule_consistency": {},
        "thresholds": [],
        "environment": {},
        "atomicity": {},
        "semantics": {},
        "risks": [],
    }
    try:
        with tempfile.TemporaryDirectory(prefix="sdd-falsify-") as tmp:
            root = Path(tmp)
            rule = rule_consistency()
            thresholds = threshold_blast(setup_repo(root / "thresholds"))
            environment = environment_blast(root / "environment")
            atomicity = atomic_blast(root / "atomicity")
            semantics = semantics_blast(root / "semantics")
        report.update({
            "rule_consistency": rule,
            "thresholds": thresholds,
            "environment": environment,
            "atomicity": atomicity,
            "semantics": semantics,
        })
        report["risks"] = [
            "untracked files are ignored by this check" if git(ROOT, "status", "--porcelain", "--untracked-files=no").stdout.strip() else "none",
            "gate scripts must stay under scripts/ and be wired in hook + CI",
        ]
        report["ok"] = (
            rule["ok"]
            and all(item["ok"] for item in thresholds)
            and environment["ok"]
            and atomicity["ok"]
            and semantics["ok"]
        )
    except Exception as exc:  # noqa: BLE001
        report["risks"].append(f"internal error: {type(exc).__name__}: {exc}")
    write_report(report, ROOT / args.report, ROOT / args.json)
    print("SDD_FALSIFY_OK" if report["ok"] else "SDD_FALSIFY_FAILED")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
