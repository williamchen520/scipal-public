"""A0/A1: read-only architecture diagnostics provider and bounded result."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

MAX_TOP_K = 20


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
