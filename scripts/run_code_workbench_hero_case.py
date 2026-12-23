#!/usr/bin/env python3
"""Run a deterministic code-workbench hero case in the SciPal sandbox.

The case compares a captured plausible proposal with a corrected proposal.
It does not call a model and does not approve a claim.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _repo_files(repo: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in repo.rglob("*"):
        if path.is_file():
            files[path.relative_to(repo).as_posix()] = path.read_text(encoding="utf-8-sig")
    return files


def _proposal_files(repo: Path, proposal: dict[str, Any]) -> dict[str, str]:
    files = _repo_files(repo)
    for item in proposal.get("files") or []:
        path = str(item.get("path") or "")
        if path:
            files[path] = str(item.get("content") or "")
    return files


def run_case(
    case: dict[str, Any],
    *,
    image: str = "scipal-app:latest",
    timeout: int = 60,
    runner: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if runner is None:
        from scripts.code_sandbox import run_sandbox

        runner = run_sandbox
    repo = Path(str(case.get("repo") or "eval/fixtures/tiny_py_repo"))
    if not repo.is_absolute():
        repo = ROOT / repo
    test_module = str(case.get("test_module") or "test_mathmod")
    results: dict[str, Any] = {}
    for label in ("bad_proposal", "good_proposal"):
        proposal = case.get(label) or {}
        files = _proposal_files(repo, proposal)
        with tempfile.TemporaryDirectory(prefix="scipal-hero-") as tmp:
            proposal_path = Path(tmp) / "proposal.json"
            proposal_path.write_text(
                json.dumps(
                    {"files": [
                        {"path": path, "content": content}
                        for path, content in sorted(files.items())
                    ]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            result = runner(
                proposal_path,
                image=image,
                test_module=test_module,
                timeout=timeout,
            )
        results[label] = {
            "status": str(result.get("status") or "unknown"),
            "exit_code": result.get("exit_code"),
            "duration_seconds": result.get("duration_seconds"),
            "stderr_tail": str(result.get("stderr") or "")[-500:],
        }
    return {
        "case_id": case.get("id"),
        "task": case.get("task"),
        "test_module": test_module,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default=str(ROOT / "eval" / "hero" / "code_workbench_hero.json"))
    parser.add_argument("--image", default="scipal-app:latest")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output", default=str(ROOT / "eval" / "results" / "code_workbench_hero.json"))
    args = parser.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    report = run_case(case, image=args.image, timeout=args.timeout)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
