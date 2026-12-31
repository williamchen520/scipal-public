"""H5.3: validate a minimal patch proposal against a pinned CodeRAG snapshot.

The validator never writes a workspace, executes code, or calls a model.
Existing files may only carry a unified diff; only new files may carry full
content. Hunks are applied in memory solely to verify that they match the
base snapshot and content hash.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from code_rag.full_file import CodeFileError, get_full_file, get_snapshot

MAX_CONTENT_BYTES = 200_000
HUNK_RE = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$"
)


class PatchProposalError(ValueError):
    """Stable failure code for an invalid or stale patch proposal."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _normalize_hash(value: Any) -> str:
    if not isinstance(value, str):
        raise PatchProposalError(
            "base_content_hash_required",
            "an existing file change requires base_content_hash",
        )
    text = value.strip().lower()
    if text.startswith("sha256:"):
        text = text[7:]
    if len(text) != 64 or any(ch not in "0123456789abcdef" for ch in text):
        raise PatchProposalError("invalid_hash", "expected a SHA-256 hex digest")
    return text


def _normalize_path(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise PatchProposalError("invalid_path", "a relative file path is required")
    if "\x00" in value or "\\" in value or value.startswith("/"):
        raise PatchProposalError("invalid_path", "path must be repo-relative POSIX")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise PatchProposalError("invalid_path", "path traversal or empty segment")
    if parts[0] == ".git" or ":" in parts[0]:
        raise PatchProposalError("invalid_path", "path targets a protected location")
    return value


def _header_path(line: str) -> str:
    value = line[4:].split("\t", 1)[0].strip()
    if value.startswith(("a/", "b/")):
        value = value[2:]
    return value


def _parse_unified_diff(diff_text: Any, path: str) -> list[dict[str, Any]]:
    if not isinstance(diff_text, str) or not diff_text.strip():
        raise PatchProposalError("diff_required", "an existing file change requires a diff")
    text = diff_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.splitlines(keepends=True)
    header_index = None
    for index, line in enumerate(lines):
        if not line.startswith("--- "):
            continue
        if index + 1 >= len(lines) or not lines[index + 1].startswith("+++ "):
            raise PatchProposalError("invalid_diff", "missing +++ file header")
        header_index = index
        break
    if header_index is None:
        raise PatchProposalError("invalid_diff", "missing ---/+++ file headers")
    old_path = _header_path(lines[header_index])
    new_path = _header_path(lines[header_index + 1])
    if "/dev/null" in {old_path, new_path}:
        raise PatchProposalError(
            "invalid_diff",
            "new/deleted file diffs are not accepted; use op=add and content",
        )
    if old_path != path or new_path != path:
        raise PatchProposalError(
            "diff_path_mismatch",
            f"diff headers target {old_path!r}/{new_path!r}, not {path!r}",
        )
    hunks: list[dict[str, Any]] = []
    index = header_index + 2
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        match = HUNK_RE.match(line.rstrip("\n"))
        if not match:
            if line.startswith(("diff --git ", "--- ")):
                raise PatchProposalError(
                    "invalid_diff",
                    "one change may contain only one file diff",
                )
            raise PatchProposalError("invalid_diff", "expected a unified hunk header")
        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        new_start = int(match.group(3))
        new_count = int(match.group(4)) if match.group(4) is not None else 1
        if old_count > 0 and old_start < 1:
            raise PatchProposalError("invalid_diff", "old hunk start must be >= 1")
        if new_count > 0 and new_start < 1:
            raise PatchProposalError("invalid_diff", "new hunk start must be >= 1")
        if old_count == 0 and new_count == 0:
            raise PatchProposalError("invalid_diff", "hunk cannot be empty")
        index += 1
        ops: list[dict[str, str]] = []
        while index < len(lines):
            body = lines[index]
            if body.startswith("@@"):
                break
            if body in {"\n", "\r\n"}:
                index += 1
                continue
            if body.startswith("diff --git "):
                raise PatchProposalError(
                    "invalid_diff",
                    "one change may contain only one file diff",
                )
            prefix = body[0]
            if prefix == "\\":
                if not ops:
                    raise PatchProposalError("invalid_diff", "no-newline marker without a line")
                ops[-1]["text"] = ops[-1]["text"].rstrip("\n")
                index += 1
                continue
            if prefix not in " +-":
                raise PatchProposalError("invalid_diff", "invalid hunk line prefix")
            ops.append({"kind": prefix, "text": body[1:]})
            index += 1
        old_seen = sum(1 for op in ops if op["kind"] in {" ", "-"})
        new_seen = sum(1 for op in ops if op["kind"] in {" ", "+"})
        if old_seen != old_count or new_seen != new_count:
            raise PatchProposalError(
                "hunk_count_mismatch",
                f"hunk at old line {old_start} has {old_seen}/{new_seen} lines, "
                f"expected {old_count}/{new_count}",
            )
        hunks.append({
            "old_start": old_start,
            "old_count": old_count,
            "new_start": new_start,
            "new_count": new_count,
            "ops": ops,
        })
    if not hunks:
        raise PatchProposalError("invalid_diff", "diff contains no hunks")
    return hunks


def apply_unified_diff(
    base_text: str,
    diff_text: str,
    path: str,
) -> tuple[str, dict[str, int]]:
    """Apply a unified diff in memory and return new text plus line stats."""
    if not isinstance(base_text, str):
        raise PatchProposalError("base_file_unavailable", "base file text is not a string")
    _normalize_path(path)
    hunks = _parse_unified_diff(diff_text, path)
    base_lines = base_text.splitlines(keepends=True)
    output: list[str] = []
    cursor = 0
    delta = 0
    for hunk_number, hunk in enumerate(hunks, 1):
        old_start = hunk["old_start"]
        old_count = hunk["old_count"]
        start = old_start - 1 if old_count else old_start
        if start < cursor:
            raise PatchProposalError(
                "hunk_out_of_order",
                f"hunk {hunk_number} overlaps a previous hunk",
            )
        if start + old_count > len(base_lines):
            raise PatchProposalError(
                "hunk_out_of_range",
                f"hunk {hunk_number} exceeds base file line count",
            )
        if hunk["new_count"] == 0:
            expected_new_start = old_start + delta - 1
        elif old_count == 0:
            expected_new_start = old_start + delta + 1
        else:
            expected_new_start = old_start + delta
        if hunk["new_start"] != expected_new_start:
            raise PatchProposalError(
                "hunk_new_start_mismatch",
                f"hunk {hunk_number} new start is {hunk['new_start']}, "
                f"expected {expected_new_start}",
            )
        old_lines = [
            op["text"] for op in hunk["ops"] if op["kind"] in {" ", "-"}
        ]
        base_slice = base_lines[start:start + old_count]
        if old_lines != base_slice:
            raise PatchProposalError(
                "hunk_mismatch",
                f"hunk {hunk_number} does not match base content",
            )
        output.extend(base_lines[cursor:start])
        output.extend(
            op["text"] for op in hunk["ops"] if op["kind"] in {" ", "+"}
        )
        cursor = start + old_count
        delta += hunk["new_count"] - old_count
    output.extend(base_lines[cursor:])
    new_text = "".join(output)
    if new_text == base_text:
        raise PatchProposalError("diff_no_changes", "diff does not change the file")
    return new_text, {
        "hunks": len(hunks),
        "lines_added": sum(
            1 for hunk in hunks for op in hunk["ops"] if op["kind"] == "+"
        ),
        "lines_removed": sum(
            1 for hunk in hunks for op in hunk["ops"] if op["kind"] == "-"
        ),
    }


def _base_file(library_id: str, path: str, snapshot_id: str, dsn: str | None) -> dict[str, Any]:
    try:
        full = get_full_file(
            library_id, path, snapshot_id=snapshot_id, dsn=dsn
        )
    except CodeFileError as exc:
        if exc.code == "file_not_found":
            code = "base_file_not_found"
        elif exc.code == "content_hash_mismatch":
            code = "base_snapshot_integrity_failure"
        elif exc.code in {"snapshot_not_found", "active_snapshot_not_found"}:
            code = "base_snapshot_not_found"
        else:
            code = "base_file_unavailable"
        raise PatchProposalError(code, str(exc)) from exc
    if (
        str(full.get("library_id") or "") != library_id
        or str(full.get("snapshot_id") or "") != snapshot_id
    ):
        raise PatchProposalError(
            "base_snapshot_integrity_failure",
            "full-file binding does not match the requested snapshot",
        )
    return full


def _ensure_new_file(
    library_id: str,
    path: str,
    snapshot_id: str,
    dsn: str | None,
) -> None:
    try:
        get_full_file(library_id, path, snapshot_id=snapshot_id, dsn=dsn)
    except CodeFileError as exc:
        if exc.code == "file_not_found":
            return
        if exc.code == "full_file_missing":
            raise PatchProposalError(
                "file_already_exists",
                f"path already exists in snapshot and cannot be added: {path}",
            ) from exc
        if exc.code == "content_hash_mismatch":
            raise PatchProposalError(
                "base_snapshot_integrity_failure", str(exc)
            ) from exc
        raise PatchProposalError("base_file_unavailable", str(exc)) from exc
    raise PatchProposalError(
        "file_already_exists",
        f"path already exists in snapshot and cannot be added: {path}",
    )


def validate_patch_proposal(
    proposal: dict[str, Any],
    *,
    dsn: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize a structured minimal-patch proposal."""
    if not isinstance(proposal, dict):
        raise PatchProposalError("proposal_required", "proposal must be an object")
    base_in = proposal.get("base")
    if not isinstance(base_in, dict):
        raise PatchProposalError("base_snapshot_required", "base object is required")
    library_id = str(base_in.get("library_id") or "")
    snapshot_id = str(base_in.get("snapshot_id") or "")
    if not library_id or not snapshot_id:
        raise PatchProposalError(
            "base_snapshot_required", "base.library_id and base.snapshot_id are required"
        )
    try:
        snapshot = get_snapshot(
            library_id, snapshot_id=snapshot_id, dsn=dsn
        )
    except CodeFileError as exc:
        raise PatchProposalError("base_snapshot_not_found", str(exc)) from exc
    for key in ("commit_sha", "package_version"):
        expected = str(base_in.get(key) or "")
        actual = str(snapshot.get(key) or "")
        if expected and expected != actual:
            raise PatchProposalError(
                "base_snapshot_mismatch",
                f"base {key} does not match snapshot {snapshot_id}",
            )
    changes_in = proposal.get("changes")
    if not isinstance(changes_in, list) or not changes_in:
        raise PatchProposalError("changes_required", "at least one change is required")
    normalized: list[dict[str, Any]] = []
    base_files: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in changes_in:
        if not isinstance(raw, dict):
            raise PatchProposalError("change_must_be_object", "each change must be an object")
        path = _normalize_path(raw.get("path"))
        if path in seen:
            raise PatchProposalError("duplicate_change_path", f"duplicate path: {path}")
        seen.add(path)
        op = raw.get("op")
        if not op:
            op = "update" if "diff" in raw else "add" if "content" in raw else ""
        if op == "update":
            if "content" in raw:
                raise PatchProposalError(
                    "existing_file_full_content_forbidden",
                    f"existing file {path} must use a diff, not full content",
                )
            base_hash = _normalize_hash(raw.get("base_content_hash"))
            diff = raw.get("diff")
            if not isinstance(diff, str) or not diff.strip():
                raise PatchProposalError("diff_required", f"diff is required for {path}")
            base_file = _base_file(library_id, path, snapshot_id, dsn)
            if _normalize_hash(base_file.get("content_hash")) != base_hash:
                raise PatchProposalError(
                    "base_content_hash_mismatch",
                    f"base content hash is stale for {path}",
                )
            new_text, stats = apply_unified_diff(
                str(base_file.get("text") or ""), diff, path
            )
            normalized.append({
                "op": "update",
                "path": path,
                "base_content_hash": base_hash,
                "diff": diff.replace("\r\n", "\n").replace("\r", "\n"),
                "new_content_hash": hashlib.sha256(
                    new_text.encode("utf-8")
                ).hexdigest(),
                "hunks": stats["hunks"],
                "lines_added": stats["lines_added"],
                "lines_removed": stats["lines_removed"],
            })
            base_files.append({
                "path": path,
                "content_hash": base_hash,
                "content_hash_verified": True,
            })
        elif op == "add":
            if str(raw.get("diff") or "").strip():
                raise PatchProposalError(
                    "new_file_diff_forbidden",
                    f"new file {path} must use content, not a diff",
                )
            if raw.get("base_content_hash"):
                raise PatchProposalError(
                    "new_file_base_hash_forbidden",
                    f"new file {path} must not carry a base hash",
                )
            content = raw.get("content")
            if not isinstance(content, str):
                raise PatchProposalError(
                    "new_file_content_required", f"new file {path} requires content"
                )
            if len(content.encode("utf-8")) > MAX_CONTENT_BYTES:
                raise PatchProposalError(
                    "content_too_large", f"new file {path} exceeds size limit"
                )
            _ensure_new_file(library_id, path, snapshot_id, dsn)
            normalized.append({
                "op": "add",
                "path": path,
                "content": content,
                "content_hash": hashlib.sha256(
                    content.encode("utf-8")
                ).hexdigest(),
                "bytes": len(content.encode("utf-8")),
            })
        else:
            raise PatchProposalError(
                "unsupported_change_op", f"unsupported change op for {path}: {op!r}"
            )
    normalized.sort(key=lambda item: item["path"])
    base_files.sort(key=lambda item: item["path"])
    base_identity = {
        "library_id": library_id,
        "snapshot_id": snapshot_id,
        "commit_sha": str(snapshot.get("commit_sha") or ""),
        "package_version": str(snapshot.get("package_version") or ""),
    }
    canonical = {"base": base_identity, "changes": normalized}
    digest = hashlib.sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    patch_hash = "sha256:" + digest
    proposal_id = str(proposal.get("proposal_id") or "") or "patch_" + digest[:16]
    return {
        "kind": "code_patch_proposal",
        "status": "proposed",
        "proposal_id": proposal_id,
        "task": str(proposal.get("task") or ""),
        "summary": str(proposal.get("summary") or ""),
        "base": {
            **base_identity,
            "ref": str(snapshot.get("ref") or ""),
            "files": base_files,
        },
        "changes": normalized,
        "patch_hash": patch_hash,
        "applied": False,
        "workspace_written": False,
        "sandbox_started": False,
        "note": "proposal only; no workspace written, applied, or executed",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an H5.3 minimal patch proposal")
    parser.add_argument("proposal")
    parser.add_argument("--dsn", default="")
    args = parser.parse_args()
    try:
        raw = json.loads(Path(args.proposal).read_text(encoding="utf-8-sig"))
        result = validate_patch_proposal(raw, dsn=args.dsn or None)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "code": "invalid_json"}))
        return 2
    except PatchProposalError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
