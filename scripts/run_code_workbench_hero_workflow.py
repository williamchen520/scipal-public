#!/usr/bin/env python3
"""Run the Hero Case through CodeWorkspace -> CodeDerivation -> ToolRelease."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _repo_files(repo: Path) -> dict[str, str]:
    return {
        path.relative_to(repo).as_posix(): path.read_text(encoding="utf-8-sig")
        for path in repo.rglob("*")
        if path.is_file()
    }


def _proposal_files(case: dict[str, Any], label: str) -> dict[str, str]:
    repo = ROOT / str(case.get("repo") or "eval/fixtures/tiny_py_repo")
    files = _repo_files(repo)
    for item in (case.get(label) or {}).get("files") or []:
        files[str(item["path"])] = str(item["content"])
    return files


def _sandbox_result(
    files: dict[str, str],
    *,
    secret: str,
    image: str,
    timeout: int,
) -> dict[str, Any]:
    from scripts.code_sandbox import run_sandbox
    from services.runtime.code_attestation import sign_result

    with tempfile.TemporaryDirectory(prefix="scipal-b1-") as tmp:
        proposal_path = Path(tmp) / "proposal.json"
        proposal_path.write_text(
            json.dumps(
                {"files": [{"path": path, "content": value} for path, value in sorted(files.items())]},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        result = run_sandbox(
            proposal_path,
            image=image,
            test_module="test_mathmod",
            timeout=timeout,
        )
    result["attestation"] = sign_result(result, secret)
    return result


def run_workflow(
    *,
    workspace_id: str = "ws_default",
    actor: str = "human",
    image: str = "scipal-app:latest",
    timeout: int = 60,
) -> dict[str, Any]:
    from services.experiments.tool_registry import ToolRegistry
    from services.governance.approvals import ApprovalRegistry
    from services.runtime.code_attestation import attestation_secret
    from services.runtime.code_workspaces import CodeWorkspaceRegistry
    from services.runtime.tool_releases import ToolReleaseRegistry, tool_release_digest

    secret = attestation_secret()
    if not secret:
        raise RuntimeError("SCIPAL_SANDBOX_ATTESTATION_SECRET is required")
    case = json.loads(
        (ROOT / "eval" / "hero" / "code_workbench_hero.json").read_text(encoding="utf-8")
    )
    registry = CodeWorkspaceRegistry()
    workspace = registry.create_workspace(
        workspace_id,
        actor,
        {
            "base_snapshot_id": "snap_hero_20261223",
            "base_tool_release": "hero-code@0.1.0",
        },
    )
    code_workspace_id = workspace["code_workspace_id"]
    results: dict[str, Any] = {}
    for label in ("bad_proposal", "good_proposal"):
        proposal = {
            "proposal_id": f"hero_{label}",
            "summary": f"Hero Case {label}",
            "files": [
                {"path": path, "content": value}
                for path, value in sorted(_proposal_files(case, label).items())
            ],
        }
        candidate = registry.create_candidate_from_proposal(
            workspace_id,
            "agent:hero-case",
            code_workspace_id,
            proposal,
            notes="Hero Case formal workflow",
        )
        await_result = _sandbox_result(
            _proposal_files(case, label),
            secret=secret,
            image=image,
            timeout=timeout,
        )
        derivation = registry.record_test_attestation(
            workspace_id,
            candidate["derivation_id"],
            await_result,
            secret=secret,
        )
        results[label] = {
            "derivation_id": candidate["derivation_id"],
            "test_status": derivation.get("test_status"),
            "sandbox_status": await_result.get("status"),
            "patch_hash": candidate.get("patch_hash"),
        }
    good_id = results["good_proposal"]["derivation_id"]
    approvals = ApprovalRegistry()
    freeze_approval = approvals.create(
        workspace_id,
        actor,
        "code.derivation.freeze",
        target_type="code_derivation",
        target_id=good_id,
        target_digest=results["good_proposal"]["patch_hash"],
    )
    tools = ToolRegistry()
    releases = ToolReleaseRegistry(tools=tools, derivations=registry, approvals=approvals)
    image_digest = str(
        (_sandbox_result(
            _proposal_files(case, "good_proposal"),
            secret=secret,
            image=image,
            timeout=timeout,
        ).get("provenance") or {}).get("image_id") or ""
    )
    release = releases.create_from_derivation(
        workspace_id,
        actor,
        {
            "derivation_id": good_id,
            "tool_id": "hero.code_workbench",
            "version": "1.0.0",
            "name": "Hero Code Workbench",
            "engine_ref": "sandbox:hero-case@1.0.0",
            "image_digest": image_digest,
            "container_image": f"scipal-app@{image_digest}",
            "license": "MIT",
            "sbom": {"bomFormat": "CycloneDX", "components": []},
            "approval_id": freeze_approval.approval_id,
        },
    )
    approve_approval = approvals.create(
        workspace_id,
        actor,
        "tool.release.approve",
        target_type="tool_release",
        target_id="hero.code_workbench@1.0.0",
        target_digest=tool_release_digest(release),
    )
    approved = releases.approve(
        workspace_id,
        actor,
        "hero.code_workbench",
        "1.0.0",
        approval_id=approve_approval.approval_id,
    )
    return {
        "ok": True,
        "workspace_id": workspace_id,
        "code_workspace_id": code_workspace_id,
        "workspace_path": workspace.get("workspace_path"),
        "results": results,
        "tool_release": {
            "tool_id": "hero.code_workbench",
            "version": "1.0.0",
            "release_status": approved.get("release_status"),
            "derivation_id": good_id,
            "approval_id": approve_approval.approval_id,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-id", default="ws_default")
    parser.add_argument("--actor", default="human")
    parser.add_argument("--image", default="scipal-app:latest")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "hero_formal_workflow_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = run_workflow(
        workspace_id=args.workspace_id,
        actor=args.actor,
        image=args.image,
        timeout=args.timeout,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
