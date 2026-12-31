"""H5.4: deterministic workspace materialization and script bundle manifest.

Materialization is local and LLM-free. It copies a pinned source root, applies
an H5.3 validated patch proposal, rebuilds package facts from the materialized
workspace, and emits a deterministic RunnableScriptBundle. It never executes
tests or claims a test result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from code_rag.package_profile import build_package_profile
from code_rag.patch_proposal import apply_unified_diff, validate_patch_proposal

SKIP_PARTS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build",
}


class MaterializationError(ValueError):
    """Stable failure code for a rejected materialization."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return _sha256_bytes(text.encode("utf-8"))


def compute_bundle_hash(payload: dict[str, Any]) -> str:
    """Return the canonical bundle digest for a payload or sealed bundle."""
    canonical = {
        key: value
        for key, value in payload.items()
        if key not in {"bundle_id", "bundle_hash"}
    }
    return _sha256_text(
        json.dumps(
            canonical,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def _git_head(root: Path) -> str:
    if not (root / ".git").exists():
        return ""
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:  # noqa: BLE001
        return ""


def _tracked_files(root: Path) -> tuple[list[str], list[str]]:
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-s", "-z"],
            capture_output=True,
        )
        if proc.returncode != 0:
            raise MaterializationError(
                "source_root_git_error",
                "unable to enumerate source root files",
            )
        files: list[str] = []
        gitlinks: list[str] = []
        for item in proc.stdout.split(b"\0"):
            if not item:
                continue
            metadata, separator, raw_path = item.partition(b"\t")
            parts = metadata.split()
            if not separator or len(parts) < 3:
                raise MaterializationError(
                    "source_root_git_error",
                    "unable to parse source root index entries",
                )
            path = raw_path.decode("utf-8", errors="replace")
            if parts[0] == b"160000":
                gitlinks.append(path)
            else:
                files.append(path)
        return sorted(files), sorted(gitlinks)
    files: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in SKIP_PARTS for part in path.relative_to(root).parts):
            continue
        files.append(rel)
    return sorted(files), []


def _require_utf8_text(path: Path, *, code: str) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeError) as exc:
        raise MaterializationError(code, f"unable to read UTF-8 text: {path}") from exc


def _verify_source_root(
    root: Path,
    proposal: dict[str, Any],
) -> dict[str, Any]:
    if not root.is_dir():
        raise MaterializationError(
            "source_root_not_found", f"source root not found: {root}"
        )
    base = proposal["base"]
    commit = str(base.get("commit_sha") or "")
    head = _git_head(root)
    git_verified: bool | None = None
    if head and len(commit) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in commit):
        if head.lower() != commit.lower():
            raise MaterializationError(
                "source_root_commit_mismatch",
                "source root git HEAD does not match the proposal snapshot",
            )
        git_verified = True
    base_verified = False
    for change in proposal["changes"]:
        if change["op"] != "update":
            continue
        source = root / change["path"]
        if not source.is_file():
            raise MaterializationError(
                "source_root_base_missing",
                f"base file missing from source root: {change['path']}",
            )
        text = _require_utf8_text(
            source, code="source_root_base_unreadable"
        )
        if _sha256_text(text) != change["base_content_hash"]:
            raise MaterializationError(
                "source_root_base_mismatch",
                f"source root file does not match base hash: {change['path']}",
            )
        base_verified = True
    if git_verified:
        proc = subprocess.run(
            [
                "git", "-C", str(root), "status", "--porcelain",
                "--untracked-files=no",
            ],
            capture_output=True,
        )
        if proc.returncode != 0:
            raise MaterializationError(
                "source_root_git_error",
                "unable to verify source root worktree status",
            )
        if proc.stdout.strip():
            raise MaterializationError(
                "source_root_dirty",
                "source root worktree has uncommitted tracked changes",
            )
    if not git_verified and not base_verified:
        raise MaterializationError(
            "source_root_unverified",
            "source root has neither a matching git HEAD nor a verifiable base file",
        )
    return {
        "git_commit_verified": git_verified,
        "base_hash_verified": base_verified,
    }


def _normalize_entrypoint(value: Any) -> dict[str, str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        target = value.strip()
        if not target:
            raise MaterializationError("invalid_entrypoint", "entrypoint is empty")
        return {
            "name": Path(target).name,
            "target": target,
            "source": "caller",
        }
    if not isinstance(value, dict):
        raise MaterializationError("invalid_entrypoint", "entrypoint must be a string or object")
    return {
        "name": str(value.get("name") or ""),
        "target": str(value.get("target") or ""),
        "source": str(value.get("source") or ""),
    }


def _auto_entrypoint(entrypoints: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str]:
    if len(entrypoints) == 1:
        return dict(entrypoints[0]), "auto_single"
    if len(entrypoints) > 1:
        return None, "selection_required"
    return None, "not_found"


def _command_for_entrypoint(entrypoint: dict[str, Any] | None) -> list[str]:
    if not entrypoint:
        return []
    target = str(entrypoint.get("target") or "")
    name = str(entrypoint.get("name") or "")
    source = str(entrypoint.get("source") or "")
    if source == "nextflow" or target.endswith(".nf"):
        return ["nextflow", "run", target] if target else []
    if ":" in target:
        module, _, attribute = target.partition(":")
        if (
            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", module)
            and attribute
            and all(
                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part)
                for part in attribute.split(".")
            )
        ):
            code = (
                "import importlib; "
                f"f=importlib.import_module({module!r}); "
                + "".join(f"f=f.{part}; " for part in attribute.split("."))
                + "raise SystemExit(f())"
            )
            return ["python", "-c", code]
        return ["python", "-m", module] if module else []
    if target.endswith(".py"):
        return ["python", target]
    if target.endswith((".r", ".R")):
        return ["Rscript", target]
    if name:
        return [name]
    return []


def _command(value: Any, entrypoint: dict[str, Any] | None) -> list[str]:
    if value is None:
        return _command_for_entrypoint(entrypoint)
    if isinstance(value, str):
        command = shlex.split(value)
    elif isinstance(value, (list, tuple)):
        command = [str(item) for item in value]
    else:
        raise MaterializationError(
            "invalid_run_command", "run_command must be a string or list"
        )
    if not command:
        raise MaterializationError("invalid_run_command", "run_command is empty")
    return command


def materialize_patch_proposal(
    proposal: dict[str, Any],
    *,
    source_root: str | Path,
    workspace_dir: str | Path,
    dsn: str | None = None,
    entrypoint: str | dict[str, Any] | None = None,
    run_command: str | list[str] | None = None,
    tests: list[str] | None = None,
    image: str = "",
    image_digest: str = "",
    language: str = "auto",
    bundle_path: str | Path | None = None,
) -> dict[str, Any]:
    """Materialize a validated patch into a new workspace and bundle."""
    validated = validate_patch_proposal(proposal, dsn=dsn)
    source = Path(source_root).expanduser().resolve()
    workspace = Path(workspace_dir).expanduser().resolve()
    if workspace.exists():
        raise MaterializationError(
            "workspace_exists",
            f"workspace directory already exists: {workspace}",
        )
    if workspace == source or workspace.is_relative_to(source):
        raise MaterializationError(
            "workspace_inside_source_root",
            "workspace must not be inside the source root",
        )
    bundle_destination: Path | None = None
    if bundle_path is not None:
        bundle_destination = Path(bundle_path).expanduser().resolve()
        if bundle_destination.is_relative_to(workspace):
            raise MaterializationError(
                "bundle_path_inside_workspace",
                "bundle manifest must be outside the materialized workspace",
            )
        if bundle_destination.is_relative_to(source):
            raise MaterializationError(
                "bundle_path_inside_source_root",
                "bundle manifest must not modify the source root",
            )
    source_info = _verify_source_root(source, validated)
    tracked, gitlinks = _tracked_files(source)
    if not tracked:
        raise MaterializationError("source_root_empty", "source root has no files")
    for change in validated["changes"]:
        path = change["path"]
        if any(path == link or path.startswith(link + "/") for link in gitlinks):
            raise MaterializationError(
                "source_root_gitlink_path",
                f"change targets an unexpanded gitlink: {path}",
            )
    source_info["skipped_gitlinks"] = gitlinks
    workspace.parent.mkdir(parents=True, exist_ok=True)
    workspace.mkdir(parents=False, exist_ok=False)
    try:
        base_hashes: dict[str, str] = {}
        for rel in tracked:
            src = source / rel
            if src.is_symlink():
                raise MaterializationError(
                    "source_root_symlink", f"symlink is not supported: {rel}"
                )
            if not src.is_file():
                raise MaterializationError(
                    "source_root_file_missing", f"tracked file missing: {rel}"
                )
            dest = workspace / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = src.read_bytes()
            dest.write_bytes(data)
            base_hashes[rel] = _sha256_bytes(data)

        changed: dict[str, str] = {}
        for change in validated["changes"]:
            path = change["path"]
            dest = workspace / path
            if change["op"] == "update":
                if not dest.is_file():
                    raise MaterializationError(
                        "update_target_missing", f"update target missing: {path}"
                    )
                base_text = _require_utf8_text(
                    dest, code="update_target_unreadable"
                )
                new_text, _stats = apply_unified_diff(
                    base_text, change["diff"], path
                )
                if _sha256_text(new_text) != change["new_content_hash"]:
                    raise MaterializationError(
                        "materialization_hash_mismatch",
                        f"patched content hash mismatch: {path}",
                    )
                dest.write_bytes(new_text.encode("utf-8"))
                changed[path] = "updated"
            elif change["op"] == "add":
                if dest.exists():
                    raise MaterializationError(
                        "add_target_exists",
                        f"new-file target already exists: {path}",
                    )
                dest.parent.mkdir(parents=True, exist_ok=True)
                content_bytes = change["content"].encode("utf-8")
                if _sha256_bytes(content_bytes) != change["content_hash"]:
                    raise MaterializationError(
                        "materialization_hash_mismatch",
                        f"added content hash mismatch: {path}",
                    )
                dest.write_bytes(content_bytes)
                changed[path] = "added"
            else:
                raise MaterializationError(
                    "unsupported_change_op", f"unsupported change op: {change['op']}"
                )

        file_rows = []
        for path in sorted(
            item.relative_to(workspace).as_posix()
            for item in workspace.rglob("*")
            if item.is_file()
        ):
            data = (workspace / path).read_bytes()
            digest = _sha256_bytes(data)
            status = changed.get(path, "unchanged")
            if status == "unchanged" and base_hashes.get(path) != digest:
                raise MaterializationError(
                    "unchanged_file_hash_mismatch",
                    f"unchanged file bytes were modified: {path}",
                )
            file_rows.append({
                "path": path,
                "sha256": digest,
                "size": len(data),
                "status": status,
            })

        profile = build_package_profile(
            workspace,
            language=language,
            snapshot_id=str(validated["base"]["snapshot_id"]),
            commit=str(validated["base"]["commit_sha"]),
        ).to_dict()
        package_name = str(profile.get("package_name") or "")
        if not profile.get("manifests") and package_name == workspace.name:
            package_name = source.name
        profile_entrypoints = list(profile.get("entrypoints") or [])
        selected = _normalize_entrypoint(entrypoint)
        if selected is None:
            selected, selection = _auto_entrypoint(profile_entrypoints)
        else:
            selection = "caller"
        command = _command(run_command, selected)
        bundle_tests = (
            [str(item) for item in tests]
            if tests is not None
            else [str(item) for item in (profile.get("tests") or [])]
        )
        environment = dict(profile.get("environment") or {})
        image_name = str(image or environment.get("runtime_image") or "")
        payload: dict[str, Any] = {
            "schema": "scipal.runnable_script_bundle.v1",
            "kind": "runnable_script_bundle",
            "proposal_id": str(validated["proposal_id"]),
            "patch_hash": str(validated["patch_hash"]),
            "base": dict(validated["base"]),
            "package": {
                "name": package_name,
                "version": str(profile.get("version") or ""),
                "language": str(profile.get("language") or ""),
                "license": str(profile.get("license") or ""),
            },
            "entrypoint": selected,
            "entrypoints": profile_entrypoints,
            "entrypoint_status": selection,
            "run_command": command,
            "runnable": bool(command),
            "execution_verified": False,
            "run_status": "not_run",
            "dependencies": list(profile.get("dependencies") or []),
            "environment": environment,
            "manifests": list(profile.get("manifests") or []),
            "image": image_name,
            "image_digest": str(image_digest or ""),
            "tests": bundle_tests,
            "test_status": "not_run",
            "tests_executed": False,
            "files": file_rows,
            "file_count": len(file_rows),
            "unchanged_file_count": sum(
                1 for row in file_rows if row["status"] == "unchanged"
            ),
            "provenance": {
                "materializer": "h5.4",
                "source_git_commit_verified": source_info["git_commit_verified"],
                "source_base_hash_verified": source_info["base_hash_verified"],
                "skipped_gitlinks": source_info["skipped_gitlinks"],
                "base_snapshot_id": str(validated["base"]["snapshot_id"]),
                "commit_sha": str(validated["base"]["commit_sha"]),
                "package_version": str(validated["base"]["package_version"]),
            },
        }
        digest = compute_bundle_hash(payload)
        bundle = {
            "schema": payload["schema"],
            "kind": payload["kind"],
            "bundle_id": "bundle_" + digest[:16],
            "bundle_hash": "sha256:" + digest,
            **{key: value for key, value in payload.items() if key not in {"schema", "kind"}},
        }
        if bundle_destination is not None:
            bundle_destination.parent.mkdir(parents=True, exist_ok=True)
            bundle_destination.write_text(
                json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        return {"workspace_path": str(workspace), "bundle": bundle}
    except Exception:
        shutil.rmtree(workspace, ignore_errors=True)
        raise


class CodeMaterializer:
    """Small reusable facade over materialize_patch_proposal."""

    def __init__(
        self,
        *,
        source_root: str | Path,
        dsn: str | None = None,
        language: str = "auto",
    ) -> None:
        self.source_root = source_root
        self.dsn = dsn
        self.language = language

    def materialize(
        self,
        proposal: dict[str, Any],
        workspace_dir: str | Path,
        **kwargs: Any,
    ) -> dict[str, Any]:
        kwargs.setdefault("dsn", self.dsn)
        kwargs.setdefault("language", self.language)
        return materialize_patch_proposal(
            proposal,
            source_root=self.source_root,
            workspace_dir=workspace_dir,
            **kwargs,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Materialize an H5.3 patch proposal")
    parser.add_argument("--proposal", required=True)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--workspace-dir", required=True)
    parser.add_argument("--bundle-path", default="")
    parser.add_argument("--dsn", default="")
    args = parser.parse_args()
    try:
        proposal = json.loads(Path(args.proposal).read_text(encoding="utf-8-sig"))
        result = materialize_patch_proposal(
            proposal,
            source_root=args.source_root,
            workspace_dir=args.workspace_dir,
            dsn=args.dsn or None,
            bundle_path=args.bundle_path or None,
        )
    except MaterializationError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code}))
        return 2
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": str(exc), "code": type(exc).__name__}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
