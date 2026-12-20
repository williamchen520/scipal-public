#!/usr/bin/env python3
"""Run pinned Archify Code Analysis as a read-only SciPal pilot."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
ARCHIFY_COMMIT = "fdca69ddb12499a0f1c9264f1857a8410bf3df49"
DEFAULT_CONFIG = ROOT / "config" / "archify.config.json"
DEFAULT_BASELINE = ROOT / "config" / "archify-baseline.json"


def summarize(findings: dict[str, Any]) -> dict[str, Any]:
    diagnostics = findings.get("diagnostics") or []
    boundary = [item for item in diagnostics if item.get("code") == "architecture/boundary"]
    return {
        "analysis": findings.get("analysis") or {},
        "rules": findings.get("rules") or [],
        "summary": findings.get("summary") or {},
        "findings": len(diagnostics),
        "boundary_findings": len(boundary),
        "boundary_ids": [item.get("id") for item in boundary],
    }


def pilot_exit_code(archify_exit: int, result: dict[str, Any]) -> int:
    if archify_exit not in {0, 1}:
        return 2
    if int(result.get("boundary_findings") or 0) > 0:
        return 1
    if not result.get("parity_ok", True):
        return 1
    return archify_exit


def _git_head(path: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=str(ROOT))
    parser.add_argument("--archify-root", default=os.environ.get("ARCHIFY_ROOT", ""))
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--baseline", default="")
    parser.add_argument("--no-baseline", action="store_true")
    parser.add_argument("--out", default=str(ROOT / "artifacts" / "archify-pilot"))
    parser.add_argument("--language", default="py")
    parser.add_argument("--fail-on", default="error")
    parser.add_argument("--allow-unpinned", action="store_true")
    parser.add_argument("--workspace-id", default="")
    parser.add_argument("--actor", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    archify_root = Path(args.archify_root or (ROOT / "third_party" / "archify")).resolve()
    if not (archify_root / "archify" / "bin" / "archify.mjs").is_file():
        print("ARCHIFY_MISSING checkout archify and pass --archify-root or ARCHIFY_ROOT", file=sys.stderr)
        return 2
    head = _git_head(archify_root)
    if not args.allow_unpinned and head != ARCHIFY_COMMIT:
        print(
            f"ARCHIFY_UNPINNED expected={ARCHIFY_COMMIT} actual={head or 'unknown'}; "
            "use the pinned checkout or --allow-unpinned",
            file=sys.stderr,
        )
        return 2
    node = shutil.which("node")
    if not node:
        print("ARCHIFY_NODE_MISSING node >= 18 is required", file=sys.stderr)
        return 2

    out = Path(args.out).resolve()
    baseline = Path(args.baseline).resolve() if args.baseline else DEFAULT_BASELINE
    if args.no_baseline or not baseline.is_file():
        baseline = None
    command = [
        node, str(archify_root / "archify" / "bin" / "archify.mjs"),
        "code-analysis", "check", str(repo_root),
        "--language", str(args.language),
        "--config", str(Path(args.config).resolve()),
        "--out", str(out),
        "--fail-on", str(args.fail_on),
        "--json",
    ]
    if baseline is not None:
        command.extend(["--baseline", str(baseline)])
    proc = subprocess.run(
        command, cwd=archify_root, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    findings_path = out / "findings.json"
    if not findings_path.is_file():
        print("ARCHIFY_NO_FINDINGS " + (proc.stderr or proc.stdout)[-800:], file=sys.stderr)
        return 2
    findings = json.loads(findings_path.read_text(encoding="utf-8"))
    result: dict[str, Any] = {
        "archify_commit": head, "pinned": head == ARCHIFY_COMMIT,
        "exit_code": proc.returncode, "out": str(out),
        "baseline": str(baseline) if baseline else "",
        **summarize(findings),
    }
    policy_path = Path(args.config).resolve()
    result["policy_path"] = str(policy_path)
    try:
        result["policy_sha256"] = hashlib.sha256(
            policy_path.read_bytes()
        ).hexdigest()
    except OSError:
        result["policy_sha256"] = ""
    try:
        from scripts.check_import_boundaries import check as check_scipal
        scipal_violations = check_scipal(repo_root)
        result["scipal_violations"] = len(scipal_violations)
        result["parity_ok"] = (
            bool(result["boundary_findings"]) == bool(scipal_violations)
        )
    except Exception as exc:  # noqa: BLE001 - parity is advisory in the pilot
        result["parity_error"] = str(exc)
    audit_failed = False
    if args.workspace_id and args.actor:
        try:
            from services.governance.code_audit import record_archify_check
            result["audit_event_id"] = record_archify_check(
                workspace_id=args.workspace_id, actor=args.actor, result=result,
            )
        except Exception as exc:  # noqa: BLE001 - caller opted into audit
            result["audit_error"] = str(exc)
            audit_failed = True
    summary_path = out / "archify-summary.json"
    result["summary_path"] = str(summary_path)
    try:
        summary_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"ARCHIFY_SUMMARY_FAILED {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"ARCHIFY commit={head[:12]} exit={proc.returncode} "
            f"boundary={result['boundary_findings']} "
            f"scipal_violations={result.get('scipal_violations', '?')} "
            f"parity={result.get('parity_ok', '?')}"
        )
    if audit_failed:
        return 2
    return pilot_exit_code(proc.returncode, result)


if __name__ == "__main__":
    raise SystemExit(main())
