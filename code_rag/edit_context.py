"""H5.2 deterministic edit context builder.

This module turns CodeRAG structure plus the H5.1 hash-verified full file into
an editable context. It never calls a model and never replaces the target file
with a snippet. The target file is mandatory and is never truncated; optional
sections are bounded by field and token budgets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from code_rag.context import parse_imports
from code_rag.db import connection
from code_rag.full_file import get_file_for_unit, get_full_file
from code_rag.package_profile import build_package_profile

REPO_LOCK = Path(__file__).with_name("repos.lock.json")
DEFAULT_TOKEN_BUDGET = 12000


def _dsn(dsn: str | None) -> str:
    value = (
        dsn
        or os.environ.get("SCIPAL_CODE_READ_DSN", "").strip()
        or os.environ.get("SCIPAL_CODE_DSN", "").strip()
    )
    if not value:
        raise SystemExit("SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required")
    return value


def _limit(value: int, default: int, maximum: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(1, min(number, maximum))


def _safe_read(root: Path, rel: str) -> str | None:
    base = root.resolve()
    path = (base / str(rel)).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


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


def _auto_source_root(repo_url: str, commit_sha: str) -> Path | None:
    if not REPO_LOCK.is_file() or not repo_url or not commit_sha:
        return None
    try:
        data = json.loads(REPO_LOCK.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for item in (data.get("repos") or {}).values():
        if item.get("url") != repo_url or item.get("commit") != commit_sha:
            continue
        root = Path(str(item.get("path") or ""))
        if root.is_dir():
            return root
    return None


def _source_root(
    root: Path | None,
    target_file: dict[str, Any],
    *,
    explicit: bool,
) -> tuple[Path | None, dict[str, Any]]:
    if root is None:
        return None, {
            "used": False,
            "resolved_by": "",
            "target_hash_verified": False,
            "git_commit_verified": None,
        }
    root = root.expanduser().resolve()
    if not root.is_dir():
        if explicit:
            raise ValueError("source_root does not exist")
        return None, {"used": False, "reason": "source_root_missing"}
    text = _safe_read(root, str(target_file.get("path") or ""))
    expected = str(target_file.get("content_hash") or "")
    if text is None or hashlib.sha256(text.encode("utf-8")).hexdigest() != expected:
        if explicit:
            raise ValueError("source_root target file does not match snapshot hash")
        return None, {"used": False, "reason": "source_root_target_mismatch"}
    commit = str(target_file.get("commit_sha") or "")
    head = _git_head(root)
    git_verified: bool | None = None
    if head and len(commit) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in commit):
        if head.lower() != commit.lower():
            if explicit:
                raise ValueError("source_root git commit does not match snapshot")
            return None, {"used": False, "reason": "source_root_commit_mismatch"}
        git_verified = True
    return root, {
        "used": True,
        "resolved_by": "parameter" if explicit else "repos.lock.json",
        "target_hash_verified": True,
        "git_commit_verified": git_verified,
    }


def _profile(root: Path, target_file: dict[str, Any], limit: int) -> tuple[dict[str, Any], bool]:
    profile = build_package_profile(
        root,
        language="auto",
        snapshot_id=str(target_file.get("snapshot_id") or ""),
        commit=str(target_file.get("commit_sha") or ""),
    ).to_dict()
    profile.pop("sbom", None)
    profile["available"] = True
    truncated = False
    for key in ("entrypoints", "public_api", "dependencies", "tests", "manifests"):
        values = list(profile.get(key) or [])
        truncated = truncated or len(values) > limit
        profile[key] = values[:limit]
    return profile, truncated


def _empty_profile(target_file: dict[str, Any]) -> dict[str, Any]:
    repo = str(target_file.get("repo_url") or "").rstrip("/").rsplit("/", 1)[-1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    return {
        "available": False,
        "reason": "source_root_not_available",
        "package_name": repo,
        "version": str(
            target_file.get("package_version") or target_file.get("ref") or ""
        ),
        "language": str(target_file.get("language") or ""),
        "snapshot_id": str(target_file.get("snapshot_id") or ""),
        "commit": str(target_file.get("commit_sha") or ""),
        "entrypoints": [],
        "public_api": [],
        "dependencies": [],
        "environment": {},
        "tests": [],
        "manifests": [],
        "license": str(target_file.get("license") or ""),
        "profile_digest": "",
    }


def _configs(
    root: Path | None,
    manifests: list[dict[str, Any]],
    *,
    max_configs: int,
    max_chars: int,
) -> tuple[list[dict[str, Any]], bool]:
    if root is None:
        return [], False
    out: list[dict[str, Any]] = []
    truncated = len(manifests) > max_configs
    for item in manifests[:max_configs]:
        path = str(item.get("path") or "")
        text = _safe_read(root, path)
        if text is None:
            continue
        cut = len(text) > max_chars
        out.append({
            "path": path,
            "sha256": str(item.get("sha256") or ""),
            "text": text[:max_chars],
            "truncated": cut,
        })
        truncated = truncated or cut
    return out, truncated


def _is_test_path(path: str, tests: list[str] | tuple[str, ...]) -> bool:
    norm = str(path or "").replace("\\", "/")
    for item in tests or ():
        target = str(item or "").replace("\\", "/").rstrip("/")
        if target and (norm == target or norm.startswith(target + "/")):
            return True
    name = norm.rsplit("/", 1)[-1].lower()
    parts = norm.lower().split("/")
    return (
        name.startswith(("test_", "test-"))
        or name.endswith(("_test.py", "_test.r", ".test.nf"))
        or ".test." in name
        or any(part in {"tests", "test", "nf-test"} for part in parts[:-1])
    )


def _unit(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "unit_id": str(row.get("unit_id") or ""),
        "symbol_name": str(row.get("symbol_name") or ""),
        "unit_type": str(row.get("unit_type") or ""),
        "path": str(row.get("path") or ""),
        "start_line": int(row.get("start_line") or 0),
        "end_line": int(row.get("end_line") or 0),
    }


def _edge_unit(row: dict[str, Any], side: str) -> dict[str, Any]:
    return {
        "unit_id": str(row.get(f"{side}_unit_id") or ""),
        "symbol_name": str(row.get(f"{side}_symbol") or ""),
        "unit_type": str(row.get(f"{side}_unit_type") or ""),
        "path": str(row.get(f"{side}_path") or ""),
        "start_line": int(row.get(f"{side}_start") or 0),
        "end_line": int(row.get(f"{side}_end") or 0),
    }


def _estimate(payload: dict[str, Any]) -> int:
    probe = {
        key: value
        for key, value in payload.items()
        if key not in {"budget", "tokens_est"}
    }
    return max(1, len(json.dumps(probe, ensure_ascii=False)) // 4)


def _trim_once(payload: dict[str, Any], truncated: dict[str, bool]) -> bool:
    if payload["configs"]:
        payload["configs"].pop()
        truncated["configs"] = True
        return True
    profile = payload["package_profile"]
    for key in ("dependencies", "public_api", "tests", "manifests"):
        if profile.get(key):
            profile[key].pop()
            truncated["package_profile"] = True
            return True
    if payload["definitions"]:
        payload["definitions"].pop()
        truncated["definitions"] = True
        return True
    incoming = payload["references"]["incoming"]
    outgoing = payload["references"]["outgoing"]
    if incoming or outgoing:
        direction = "incoming" if len(incoming) >= len(outgoing) else "outgoing"
        payload["references"][direction].pop()
        truncated["references"] = True
        return True
    for key in ("tests", "imports"):
        if payload[key]:
            payload[key].pop()
            truncated[key] = True
            return True
    return False


def build_edit_context(
    library_id: str,
    *,
    unit_id: str = "",
    path: str = "",
    snapshot_id: str | None = None,
    source_root: str | Path | None = None,
    max_tokens: int = DEFAULT_TOKEN_BUDGET,
    max_definitions: int = 40,
    max_relations: int = 20,
    max_tests: int = 10,
    max_imports: int = 40,
    max_configs: int = 6,
    max_config_chars: int = 6000,
    max_profile_items: int = 40,
    dsn: str | None = None,
) -> dict[str, Any]:
    """Build a deterministic, budgeted editing context for one file or unit."""
    library = str(library_id or "")
    target_unit_id = str(unit_id or "")
    target_path = str(path or "")
    if not library:
        raise ValueError("library_id is required")
    if not target_unit_id and not target_path:
        raise ValueError("unit_id or path is required")
    if target_unit_id:
        target_file = get_file_for_unit(
            library, target_unit_id, snapshot_id=snapshot_id, dsn=dsn
        )
        if target_path and target_path != target_file.get("path"):
            raise ValueError("path does not match unit")
    else:
        target_file = get_full_file(
            library, target_path, snapshot_id=snapshot_id, dsn=dsn
        )
    target_path = str(target_file["path"])
    max_tokens = max(200, min(int(max_tokens), 20000))
    max_definitions = _limit(max_definitions, 40, 200)
    max_relations = _limit(max_relations, 20, 100)
    max_tests = _limit(max_tests, 10, 100)
    max_imports = _limit(max_imports, 40, 200)
    max_configs = _limit(max_configs, 6, 20)
    max_config_chars = max(100, min(int(max_config_chars), 50000))
    max_profile_items = _limit(max_profile_items, 40, 200)

    root: Path | None = None
    source_info: dict[str, Any]
    if source_root:
        root, source_info = _source_root(
            Path(source_root), target_file, explicit=True
        )
    else:
        auto = _auto_source_root(
            str(target_file.get("repo_url") or ""),
            str(target_file.get("commit_sha") or ""),
        )
        root, source_info = _source_root(auto, target_file, explicit=False)
    if root is not None:
        profile, profile_truncated = _profile(root, target_file, max_profile_items)
    else:
        profile, profile_truncated = _empty_profile(target_file), False
    configs, configs_truncated = _configs(
        root,
        list(profile.get("manifests") or []),
        max_configs=max_configs,
        max_chars=max_config_chars,
    )

    snapshot = str(target_file.get("snapshot_id") or "")
    file_id = str(target_file.get("file_id") or "")
    file_unit_id = str(target_file.get("unit_id") or "")
    with connection(_dsn(dsn)) as conn:
        unit_rows = conn.execute(
            "SELECT u.unit_id,u.symbol_name,u.unit_type,u.start_line,u.end_line,f.path "
            "FROM code_rag.code_units u JOIN code_rag.code_files f ON f.file_id=u.file_id "
            "WHERE u.library_id=%s AND u.snapshot_id=%s AND u.file_id=%s "
            "AND u.unit_type <> 'file' ORDER BY u.start_line,u.unit_id LIMIT 500",
            (library, snapshot, file_id),
        ).fetchall()
        definitions = [_unit(row) for row in unit_rows[:max_definitions]]
        all_ids = [str(row["unit_id"]) for row in unit_rows]
        target_ids = [target_unit_id] if target_unit_id else all_ids
        target_set = set(target_ids)
        incoming: list[dict[str, Any]] = []
        outgoing: list[dict[str, Any]] = []
        ref_truncated = False
        if target_ids:
            edge_limit = max(100, max_relations * 10)
            ref_rows = conn.execute(
                "SELECT e.src_unit_id,e.dst_unit_id,e.relation,e.source,e.confidence,"
                "su.symbol_name AS src_symbol,su.unit_type AS src_unit_type,"
                "su.start_line AS src_start,su.end_line AS src_end,sf.path AS src_path,"
                "du.symbol_name AS dst_symbol,du.unit_type AS dst_unit_type,"
                "du.start_line AS dst_start,du.end_line AS dst_end,df.path AS dst_path "
                "FROM code_rag.code_edges e "
                "JOIN code_rag.code_units su ON su.unit_id=e.src_unit_id "
                "JOIN code_rag.code_files sf ON sf.file_id=su.file_id "
                "JOIN code_rag.code_units du ON du.unit_id=e.dst_unit_id "
                "JOIN code_rag.code_files df ON df.file_id=du.file_id "
                "WHERE e.library_id=%s "
                "AND (e.src_unit_id = ANY(%s) OR e.dst_unit_id = ANY(%s)) "
                "AND e.relation <> 'contains' "
                "ORDER BY e.relation,e.src_unit_id,e.dst_unit_id LIMIT %s",
                (library, target_ids, target_ids, edge_limit),
            ).fetchall()
            ref_truncated = len(ref_rows) >= edge_limit
            for row in ref_rows:
                src, dst = str(row["src_unit_id"]), str(row["dst_unit_id"])
                if dst in target_set and src not in target_set:
                    incoming.append({
                        **_edge_unit(row, "src"),
                        "relation": str(row["relation"]),
                        "source": str(row["source"]),
                        "confidence": str(row["confidence"]),
                    })
                elif src in target_set and dst not in target_set:
                    outgoing.append({
                        **_edge_unit(row, "dst"),
                        "relation": str(row["relation"]),
                        "source": str(row["source"]),
                        "confidence": str(row["confidence"]),
                    })
            ref_truncated = (
                ref_truncated
                or len(incoming) > max_relations
                or len(outgoing) > max_relations
            )
            incoming = incoming[:max_relations]
            outgoing = outgoing[:max_relations]

        test_rows: list[dict[str, Any]] = []
        tests_truncated = False
        test_paths = list(profile.get("tests") or [])
        tests: list[dict[str, Any]] = []
        seen_tests: set[tuple[str, str]] = set()

        def add_test(item: dict[str, Any]) -> None:
            nonlocal tests_truncated
            key = (str(item.get("path") or ""), str(item.get("unit_id") or ""))
            if key in seen_tests:
                return
            if not item.get("unit_id") and any(
                str(existing.get("path") or "") == key[0] for existing in tests
            ):
                return
            if len(tests) >= max_tests:
                tests_truncated = True
                return
            seen_tests.add(key)
            tests.append(item)

        if _is_test_path(target_path, test_paths):
            add_test({
                "path": target_path,
                "unit_id": "",
                "symbol_name": "",
                "unit_type": "",
                "start_line": 0,
                "end_line": 0,
                "relation": "self",
                "source": "path",
                "confidence": "high",
                "reason": "target file is a test file",
            })
        if target_ids:
            test_limit = max(20, max_tests * 5)
            test_rows = conn.execute(
                "SELECT u.unit_id,u.symbol_name,u.unit_type,u.start_line,u.end_line,"
                "f.path,e.relation,e.source,e.confidence "
                "FROM code_rag.code_edges e "
                "JOIN code_rag.code_units u ON u.unit_id=e.src_unit_id "
                "JOIN code_rag.code_files f ON f.file_id=u.file_id "
                "WHERE e.library_id=%s AND e.dst_unit_id = ANY(%s) "
                "AND e.relation='calls' ORDER BY f.path,u.unit_id LIMIT %s",
                (library, target_ids, test_limit),
            ).fetchall()
            tests_truncated = tests_truncated or len(test_rows) >= test_limit
            for row in test_rows:
                if not _is_test_path(str(row["path"]), test_paths):
                    continue
                add_test({
                    "path": str(row["path"]),
                    "unit_id": str(row["unit_id"]),
                    "symbol_name": str(row["symbol_name"]),
                    "unit_type": str(row["unit_type"]),
                    "start_line": int(row["start_line"] or 0),
                    "end_line": int(row["end_line"] or 0),
                    "relation": str(row["relation"]),
                    "source": str(row["source"]),
                    "confidence": str(row["confidence"]),
                    "reason": "call edge",
                })
        target_stem = Path(target_path).stem.lower()
        for candidate in test_paths:
            suffix = Path(candidate).suffix.lower()
            if suffix not in {".py", ".r", ".rmd", ".qmd", ".nf"}:
                continue
            if target_stem and target_stem in Path(candidate).stem.lower():
                add_test({
                    "path": str(candidate),
                    "unit_id": "",
                    "symbol_name": "",
                    "unit_type": "",
                    "start_line": 0,
                    "end_line": 0,
                    "relation": "name_match",
                    "source": "package_profile",
                    "confidence": "low",
                    "reason": "test file name matches target module",
                })

        import_rows = conn.execute(
            "SELECT e.dst_unit_id,df.path AS dst_path "
            "FROM code_rag.code_edges e "
            "LEFT JOIN code_rag.code_units du ON du.unit_id=e.dst_unit_id "
            "LEFT JOIN code_rag.code_files df ON df.file_id=du.file_id "
            "WHERE e.library_id=%s AND e.src_unit_id=%s AND e.relation='imports' "
            "ORDER BY e.dst_unit_id LIMIT %s",
            (library, file_unit_id, max_imports * 2),
        ).fetchall()
    raw_imports = list(parse_imports(str(target_file.get("text") or "")))
    for row in import_rows:
        value = str(row.get("dst_path") or row.get("dst_unit_id") or "")
        for prefix in ("unresolved:", "cross_language:"):
            if value.startswith(prefix):
                value = value[len(prefix):]
        if value and not value.startswith("unresolved:"):
            raw_imports.append(value)
    imports: list[str] = []
    seen_imports: set[str] = set()
    for line in raw_imports:
        line = str(line).strip()
        if line and line not in seen_imports:
            seen_imports.add(line)
            imports.append(line)
    imports_truncated = len(imports) > max_imports
    imports = imports[:max_imports]

    entrypoints = list(profile.get("entrypoints") or [])
    base = {
        "library_id": library,
        "snapshot_id": snapshot,
        "source_id": str(target_file.get("source_id") or ""),
        "commit_sha": str(target_file.get("commit_sha") or ""),
        "ref": str(target_file.get("ref") or ""),
        "package_version": str(target_file.get("package_version") or ""),
        "path": target_path,
        "language": str(target_file.get("language") or ""),
        "file_id": file_id,
        "file_unit_id": file_unit_id,
        "content_hash": str(target_file.get("content_hash") or ""),
        "full_file": True,
        "hash_verified": bool(target_file.get("hash_verified")),
    }
    edit_policy = {
        "base_snapshot_id": snapshot,
        "base_content_hash": base["content_hash"],
        "existing_file_mode": "minimal_diff_required",
        "full_content_for_new_files": True,
        "snippet_fallback": False,
    }
    payload: dict[str, Any] = {
        "kind": "code_edit_context",
        "library_id": library,
        "base": base,
        "target_file": target_file,
        "target_unit": target_file.get("requested_unit") if target_unit_id else None,
        "definitions": definitions,
        "references": {"incoming": incoming, "outgoing": outgoing},
        "imports": imports,
        "tests": tests,
        "package_profile": profile,
        "configs": configs,
        "entrypoints": entrypoints,
        "edit_policy": edit_policy,
        "source_root": source_info,
    }
    truncated = {
        "target_file": False,
        "definitions": len(unit_rows) > max_definitions,
        "references": ref_truncated,
        "tests": tests_truncated,
        "imports": imports_truncated,
        "configs": configs_truncated,
        "package_profile": profile_truncated,
    }
    target_tokens = max(
        1, len(json.dumps(target_file, ensure_ascii=False)) // 4
    )
    mandatory_tokens = max(
        1,
        len(json.dumps(
            {"base": base, "target_file": target_file, "edit_policy": edit_policy},
            ensure_ascii=False,
        )) // 4,
    )
    while _estimate(payload) > max_tokens and _trim_once(payload, truncated):
        pass
    payload["truncation"] = truncated
    payload["tokens_est"] = _estimate(payload)
    payload["budget"] = {
        "max_tokens": max_tokens,
        "tokens_est": payload["tokens_est"],
        "target_file_tokens_est": target_tokens,
        "mandatory_tokens_est": mandatory_tokens,
        "within_budget": payload["tokens_est"] <= max_tokens,
        "target_file_exceeds_budget": target_tokens > max_tokens,
        "field_limits": {
            "max_definitions": max_definitions,
            "max_relations": max_relations,
            "max_tests": max_tests,
            "max_imports": max_imports,
            "max_configs": max_configs,
            "max_config_chars": max_config_chars,
            "max_profile_items": max_profile_items,
        },
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Build an H5.2 CodeRAG edit context")
    parser.add_argument("--library-id", required=True)
    parser.add_argument("--unit-id", default="")
    parser.add_argument("--path", default="")
    parser.add_argument("--snapshot-id", default="")
    parser.add_argument("--source-root", default="")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_TOKEN_BUDGET)
    parser.add_argument("--dsn", default="")
    args = parser.parse_args()
    result = build_edit_context(
        args.library_id,
        unit_id=args.unit_id,
        path=args.path,
        snapshot_id=args.snapshot_id or None,
        source_root=args.source_root or None,
        max_tokens=args.max_tokens,
        dsn=args.dsn or None,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
