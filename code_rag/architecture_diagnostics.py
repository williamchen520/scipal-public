"""A0/A1: read-only architecture diagnostics provider and bounded result."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Protocol

MAX_TOP_K = 20
ARCHIFY_COMMIT = "fdca69ddb12499a0f1c9264f1857a8410bf3df49"


class ArchitectureDiagnosticsProvider(Protocol):
    def architecture_diagnostics(
        self, *, snapshot_id: str, commit: str = "", scope: str = "package",
        baseline: bool = True, top_k: int = 10,
    ) -> dict[str, Any]: ...


def _unavailable(reason: str, snapshot_id: str, commit: str) -> dict[str, Any]:
    return {
        "available": False, "reason": reason,
        "snapshot_id": snapshot_id, "commit": commit,
    }


def _bounded(value: Any, max_chars: int = 1200) -> Any:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(text) <= max_chars:
        return value
    return {"truncated": True, "preview": text[:max_chars]}


def _finding(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(item.get("id") or ""),
        "code": str(item.get("code") or ""),
        "severity": str(item.get("severity") or ""),
        "dimension": str(item.get("dimension") or ""),
        "confidence": item.get("confidence"),
        "message": str(item.get("message") or "")[:1000],
        "where": str(item.get("where") or "")[:300],
        "subject": _bounded(item.get("subject") or {}),
        "evidence": _bounded(item.get("evidence") or {}),
        "supported_fixes": list(item.get("supportedFixes") or [])[:5],
    }


def normalize_architecture_diagnostics(
    raw: dict[str, Any], *, snapshot_id: str, commit: str = "",
    scope: str = "package", baseline: bool = True, top_k: int = 10,
) -> dict[str, Any]:
    limit = max(1, min(int(top_k), MAX_TOP_K))
    diagnostics = list(raw.get("diagnostics") or raw.get("findings") or [])
    boundary = [
        item for item in diagnostics if item.get("code") == "architecture/boundary"
    ]
    return {
        "available": True,
        "snapshot_id": snapshot_id,
        "commit": commit or str(raw.get("commit") or ""),
        "scope": scope, "baseline": bool(baseline),
        "analysis": dict(raw.get("analysis") or {}),
        "rules": list(raw.get("rules") or []),
        "summary": dict(raw.get("summary") or {}),
        "total_findings": len(diagnostics),
        "boundary_findings": len(boundary),
        "findings": [_finding(item) for item in diagnostics[:limit]],
        "truncated": len(diagnostics) > limit,
    }


class FakeArchitectureDiagnosticsProvider:
    """In-memory provider for contract tests without Node or Archify."""

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    def architecture_diagnostics(
        self, *, snapshot_id: str, commit: str = "", scope: str = "package",
        baseline: bool = True, top_k: int = 10,
    ) -> dict[str, Any]:
        return normalize_architecture_diagnostics(
            self.raw, snapshot_id=snapshot_id, commit=commit,
            scope=scope, baseline=baseline, top_k=top_k,
        )


class SnapshotArtifactDiagnosticsProvider:
    """Read an Archify findings.json pinned to one snapshot/commit."""

    def __init__(
        self, path: str | Path, *, snapshot_id: str = "", commit: str = "",
    ) -> None:
        self.path = Path(path)
        self.snapshot_id = snapshot_id
        self.commit = commit

    def architecture_diagnostics(
        self, *, snapshot_id: str, commit: str = "", scope: str = "package",
        baseline: bool = True, top_k: int = 10,
    ) -> dict[str, Any]:
        if self.snapshot_id and snapshot_id and self.snapshot_id != snapshot_id:
            return _unavailable("snapshot_mismatch", snapshot_id, commit)
        if self.commit and commit and self.commit != commit:
            return _unavailable("commit_mismatch", snapshot_id, commit)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return _unavailable("artifact_missing", snapshot_id, commit)
        except (OSError, ValueError):
            return _unavailable("artifact_invalid", snapshot_id, commit)
        if not isinstance(raw, dict) or not (
            "diagnostics" in raw or "findings" in raw
        ):
            return _unavailable("artifact_not_findings", snapshot_id, commit)
        return normalize_architecture_diagnostics(
            raw, snapshot_id=snapshot_id or self.snapshot_id,
            commit=commit or self.commit, scope=scope,
            baseline=baseline, top_k=top_k,
        )


def _git_head(path: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


class LiveArchifyDiagnosticsProvider:
    """Optional pinned sidecar; disabled unless explicitly enabled."""

    def __init__(
        self, repo_root: str | Path, archify_root: str | Path,
        config_path: str | Path, *, snapshot_id: str = "", commit: str = "",
        language: str = "py", timeout: float = 180.0,
        archify_commit: str = ARCHIFY_COMMIT, enabled: bool = False,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.archify_root = Path(archify_root).resolve()
        self.config_path = Path(config_path).resolve()
        self.snapshot_id = snapshot_id
        self.commit = commit
        self.language = language
        self.timeout = timeout
        self.archify_commit = archify_commit
        self.enabled = enabled

    def architecture_diagnostics(
        self, *, snapshot_id: str, commit: str = "", scope: str = "package",
        baseline: bool = True, top_k: int = 10,
    ) -> dict[str, Any]:
        if not self.enabled:
            return _unavailable("live_disabled", snapshot_id, commit)
        if self.snapshot_id and snapshot_id != self.snapshot_id:
            return _unavailable("snapshot_mismatch", snapshot_id, commit)
        if self.commit and commit != self.commit:
            return _unavailable("commit_mismatch", snapshot_id, commit)
        if self.archify_commit and _git_head(self.archify_root) != self.archify_commit:
            return _unavailable("archify_unpinned", snapshot_id, commit)
        if self.commit and _git_head(self.repo_root) != self.commit:
            return _unavailable("commit_mismatch", snapshot_id, commit)
        node = shutil.which("node")
        if not node:
            return _unavailable("node_missing", snapshot_id, commit)
        with tempfile.TemporaryDirectory(prefix="scipal-archify-") as tmp:
            out = Path(tmp)
            command = [
                node, str(self.archify_root / "archify" / "bin" / "archify.mjs"),
                "code-analysis", "check", str(self.repo_root),
                "--language", self.language,
                "--config", str(self.config_path),
                "--out", str(out), "--fail-on", "never", "--json",
            ]
            try:
                proc = subprocess.run(
                    command, cwd=self.archify_root, capture_output=True,
                    text=True, encoding="utf-8", errors="replace",
                    timeout=self.timeout,
                )
            except subprocess.TimeoutExpired:
                return _unavailable("archify_timeout", snapshot_id, commit)
            except OSError:
                return _unavailable("archify_failed", snapshot_id, commit)
            findings_path = out / "findings.json"
            if not findings_path.is_file():
                return _unavailable("archify_no_findings", snapshot_id, commit)
            try:
                raw = json.loads(findings_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return _unavailable("archify_invalid", snapshot_id, commit)
        return normalize_architecture_diagnostics(
            raw, snapshot_id=snapshot_id, commit=commit or self.commit,
            scope=scope, baseline=baseline, top_k=top_k,
        )


def live_archify_provider_from_env(
    repo_root: str | Path, archify_root: str | Path, config_path: str | Path,
    **kwargs: Any,
) -> LiveArchifyDiagnosticsProvider | None:
    if os.environ.get("SCIPAL_ARCHIFY_LIVE", "").strip().lower() not in {
        "1", "true", "yes", "on",
    }:
        return None
    return LiveArchifyDiagnosticsProvider(
        repo_root, archify_root, config_path, enabled=True, **kwargs,
    )
