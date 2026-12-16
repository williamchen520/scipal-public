"""K2: deterministic ToolContract draft inspection.

Code/CLI/schema extraction is deterministic. Documentation and literature are
retrieved separately through the existing RAG gateway; the result is a draft
for human review, never an approved contract.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from typing import Any, Callable

from services.rag_control.gateway import query as gateway_query

CRITICAL_HINTS = (
    "threshold", "cutoff", "resolution", "min_", "max_", "min", "max", "version", "build",
    "reference", "genome", "database", "model", "weights", "seed",
)


class ToolInspectorError(ValueError):
    def __init__(self, message: str, code: str = "tool_inspector_error") -> None:
        super().__init__(message)
        self.code = code


def _literal(node: Any, default: Any = None) -> Any:
    try:
        return ast.literal_eval(node)
    except Exception:  # noqa: BLE001
        return default


def _type_name(node: Any) -> str:
    return node.id if isinstance(node, ast.Name) else "unknown"


def _candidate(name: str, default: Any, param_type: str, help_text: str, source: str, ref: str) -> dict[str, Any]:
    return {
        "name": name, "default": default, "type": param_type, "help": help_text,
        "sources": [{"kind": source, "ref": ref}],
    }


def _canonical_digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _source_digest(source: dict[str, Any]) -> dict[str, Any]:
    kind = str(source.get("kind") or "")
    if "text" in source:
        content = str(source.get("text") or "")
        return {
            "kind": kind,
            "sha256": _canonical_digest({"kind": kind, "text": content}),
            "size": len(content.encode("utf-8")),
        }
    if "schema" in source:
        schema = source.get("schema")
        raw = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
        return {
            "kind": kind,
            "sha256": _canonical_digest({"kind": kind, "schema": schema}),
            "size": len(raw.encode("utf-8")),
        }
    extra = {key: value for key, value in source.items() if key not in {"text", "schema"}}
    return {"kind": kind, "sha256": _canonical_digest({"kind": kind, "payload": extra}), "size": 0}


def _episode_id(tool_id: str, tool_version: str, code_digest: str, source_digests: list[dict[str, Any]]) -> str:
    raw = {
        "tool_id": tool_id,
        "tool_version": tool_version,
        "code_digest": code_digest,
        "sources": source_digests,
    }
    return "insp_" + _canonical_digest(raw)[:20]


def _semantic_digest(items: list[dict[str, Any]]) -> str:
    """Digest evidence identity/version without treating retrieval scores as inputs."""
    normalized = [
        {
            "parameter": str(item.get("parameter") or ""),
            "source_kind": str(item.get("source_kind") or ""),
            "ref": str(item.get("ref") or ""),
            "evidence_id": str(item.get("evidence_id") or ""),
            "doc_version": str(item.get("doc_version") or ""),
        }
        for item in items or []
        if isinstance(item, dict)
    ]
    return _canonical_digest(normalized)


def _param_provenance(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    provenance = []
    for source in candidate.get("sources") or []:
        if not isinstance(source, dict):
            continue
        kind = str(source.get("kind") or "")
        ref = str(source.get("ref") or "")
        provenance.append({
            "source_kind": "tool_source",
            "kind": kind,
            "ref": f"{kind}:{ref}" if kind else ref,
        })
    return provenance


def _evidence_provenance(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    provenance = []
    for item in evidence or []:
        if not isinstance(item, dict):
            continue
        provenance.append({
            "source_kind": str(item.get("source_kind") or ""),
            "ref": str(item.get("ref") or ""),
            "evidence_id": str(item.get("evidence_id") or ""),
        })
    return provenance


def _payload_items(payload: dict[str, Any], field: str) -> list[dict[str, Any]]:
    raw = payload.get(field)
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ToolInspectorError(f"{field} must be a list", "invalid_inspection")
    items = []
    for item in raw:
        if isinstance(item, dict):
            entry = dict(item)
            entry.setdefault("status", "candidate")
            provenance = list(entry.get("provenance") or [])
            provenance.append({"source_kind": "payload", "ref": f"payload:{field}"})
            entry["provenance"] = provenance
            items.append(entry)
        else:
            items.append({
                "kind": field,
                "value": item,
                "status": "candidate",
                "provenance": [{"source_kind": "payload", "ref": f"payload:{field}"}],
            })
    return items


def _payload_validation_refs(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw = payload.get("validation_refs")
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ToolInspectorError("validation_refs must be a list", "invalid_inspection")
    refs = []
    for item in raw:
        if isinstance(item, dict):
            entry = dict(item)
            entry.setdefault("source_kind", "payload")
            entry.setdefault("ref", "payload:validation_refs")
            refs.append(entry)
        elif isinstance(item, str):
            refs.append({"source_kind": "payload", "ref": item})
        else:
            refs.append({"source_kind": "payload", "ref": "payload:validation_refs", "value": item})
    return refs


def extract_argparse(source: str) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ToolInspectorError(f"invalid python source: {exc}", "invalid_python_source") from exc
    found: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        flags = []
        for arg in node.args:
            value = _literal(arg)
            if isinstance(value, str):
                flags.append(value)
        dest = ""
        default = None
        help_text = ""
        param_type = "string"
        for keyword in node.keywords:
            value = _literal(keyword.value)
            if keyword.arg == "dest":
                dest = str(value or "")
            elif keyword.arg == "default":
                default = value
            elif keyword.arg == "help":
                help_text = str(value or "")
            elif keyword.arg == "type":
                param_type = _type_name(keyword.value)
        name = dest or (flags[-1].lstrip("-").replace("-", "_") if flags else "")
        if name:
            found.append(_candidate(name, default, param_type, help_text, "python_argparse", f"line:{getattr(node, 'lineno', 0)}"))
    return found


def extract_cli_help(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    pattern = re.compile(r"^\s*(?:-[A-Za-z],\s*)?--([A-Za-z0-9][A-Za-z0-9-]*)(?:\s+([A-Z][A-Z0-9_.-]*))?(?:\s{2,}(.*))?$")
    for line in str(text or "").splitlines():
        match = pattern.match(line)
        if not match:
            continue
        name = match.group(1).replace("-", "_")
        found.append(_candidate(name, None, (match.group(2) or "string").lower(), (match.group(3) or "").strip(), "cli_help", "cli_help"))
    return found


def extract_json_schema(schema: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(schema, dict) or not isinstance(schema.get("properties"), dict):
        return []
    required = set(schema.get("required") or [])
    found: list[dict[str, Any]] = []
    for name, spec in schema["properties"].items():
        if not isinstance(spec, dict):
            continue
        found.append(_candidate(
            str(name), spec.get("default"), str(spec.get("type") or "string"),
            str(spec.get("description") or ""), "json_schema", f"schema:{name}",
        ))
        if name in required:
            found[-1]["required"] = True
    return found


def extract_nextflow_params(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    pattern = re.compile(r"params\.([A-Za-z_]\w*)\s*=\s*([^\n#]+)")
    for name, raw in pattern.findall(str(text or "")):
        value = raw.strip().strip('"').strip("'")
        default: Any = value
        if value.lower() in {"true", "false"}:
            default = value.lower() == "true"
        elif re.fullmatch(r"-?\d+", value):
            default = int(value)
        found.append(_candidate(name, default, type(default).__name__, "", "nextflow_params", "nextflow.config"))
    return found


class RagEvidenceResolver:
    """Separate docs and literature retrieval, no cross-corpus score merging."""

    def __init__(self, query_fn: Callable[..., dict[str, Any]] | None = None, top_k: int = 5) -> None:
        self.query_fn = query_fn or gateway_query
        self.top_k = int(top_k)

    def resolve(self, tool_id: str, tool_version: str, parameter: str) -> dict[str, Any]:
        query_text = f"{tool_id} {tool_version} parameter {parameter} default range meaning"
        result = {"docs": [], "literature": [], "errors": []}
        for capability, target in (("tool_doc_search", "docs"), ("evidence_search", "literature")):
            try:
                kwargs = {"capability": capability, "library_id": "", "query_text": query_text, "top_k": self.top_k}
                if target == "docs":
                    kwargs["filters"] = {"source_kind": "tool_doc", "tool_id": tool_id, "tool_version": tool_version}
                payload = self.query_fn(**kwargs)
            except Exception as exc:  # noqa: BLE001
                result["errors"].append({"capability": capability, "error": str(exc)})
                continue
            for item in (payload or {}).get("results") or []:
                if not isinstance(item, dict):
                    continue
                if target == "docs":
                    result[target].append({
                        "source_kind": "tool_doc",
                        "text": str(item.get("text") or ""),
                        "ref": str(item.get("path") or item.get("doc_id") or ""),
                        "title": str(item.get("title") or ""),
                        "heading": str(item.get("heading") or ""),
                        "score": item.get("score"), "evidence_id": item.get("evidence_id") or "",
                        "tool_id": item.get("tool_id") or "",
                        "tool_version": item.get("tool_version") or "",
                        "doc_version": item.get("doc_version") or "",
                        "source_url": item.get("source_url") or "",
                        "license": item.get("license") or "",
                    })
                else:
                    result[target].append({
                        "source_kind": "literature",
                        "text": str(item.get("paragraph") or ""),
                        "ref": f"{item.get('paper_id') or ''}/{item.get('para_id') or ''}".strip("/"),
                        "paper_id": item.get("paper_id") or "", "para_id": item.get("para_id") or "",
                        "score": item.get("score"), "evidence_id": item.get("evidence_id") or "",
                    })
        return result


def _merge(found: dict[str, dict[str, Any]], items: list[dict[str, Any]], conflicts: list[dict[str, Any]]) -> None:
    for item in items:
        name = item["name"]
        if name not in found:
            found[name] = {**item, "sources": list(item["sources"]), "conflicts": []}
            continue
        existing = found[name]
        existing["sources"].extend(item["sources"])
        if existing.get("default") != item.get("default") and existing.get("default") is not None and item.get("default") is not None:
            existing["conflicts"].append({"field": "default", "values": [existing.get("default"), item.get("default")], "source": item["sources"]})
            conflicts.append({"parameter": name, "field": "default", "values": [existing.get("default"), item.get("default")]})
        if not existing.get("help") and item.get("help"):
            existing["help"] = item["help"]


class ToolInspector:
    def __init__(self, resolver: RagEvidenceResolver | None = None) -> None:
        self.resolver = resolver or RagEvidenceResolver()

    def inspect(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ToolInspectorError("inspection payload must be an object")
        tool_id = str(payload.get("tool_id") or "").strip()
        tool_version = str(payload.get("tool_version") or "").strip()
        code_digest = str(payload.get("code_digest") or "").strip()
        if not tool_id or not tool_version or not code_digest:
            raise ToolInspectorError("tool_id, tool_version and code_digest are required", "invalid_inspection")
        found: dict[str, dict[str, Any]] = {}
        conflicts: list[dict[str, Any]] = []
        sources = payload.get("sources") or []
        if not isinstance(sources, list):
            raise ToolInspectorError("sources must be a list", "invalid_inspection")
        payload_known_issues = _payload_items(payload, "known_issues")
        payload_failure_modes = _payload_items(payload, "failure_modes")
        payload_recommended_checks = _payload_items(payload, "recommended_checks")
        validation_refs = _payload_validation_refs(payload)
        for source in sources:
            if not isinstance(source, dict):
                continue
            kind = str(source.get("kind") or "")
            if kind == "python_argparse":
                items = extract_argparse(str(source.get("text") or ""))
            elif kind == "cli_help":
                items = extract_cli_help(str(source.get("text") or ""))
            elif kind == "json_schema":
                items = extract_json_schema(source.get("schema") or {})
            elif kind == "nextflow_params":
                items = extract_nextflow_params(str(source.get("text") or ""))
            else:
                continue
            _merge(found, items, conflicts)
        evidence_errors: list[dict[str, Any]] = []
        for name, candidate in found.items():
            evidence = self.resolver.resolve(tool_id, tool_version, name)
            evidence_errors.extend(evidence.get("errors") or [])
            candidate["docs_evidence"] = evidence.get("docs") or []
            candidate["literature_evidence"] = evidence.get("literature") or []
            has_evidence = bool(candidate["docs_evidence"] or candidate["literature_evidence"])
            hinted = any(token in name.lower() for token in CRITICAL_HINTS)
            candidate["criticality"] = "candidate" if (has_evidence or hinted) else "unspecified"
            candidate["gate_policy"] = "review_required" if candidate["criticality"] == "candidate" else "none"
            if candidate["docs_evidence"]:
                candidate["confidence"] = "high" if candidate["default"] is not None else "medium"
            elif candidate["literature_evidence"]:
                candidate["confidence"] = "low"
            else:
                candidate["confidence"] = "unknown"
        known_issues: list[dict[str, Any]] = []
        failure_modes: list[dict[str, Any]] = []
        recommended_checks: list[dict[str, Any]] = []
        semantic_evidence: list[dict[str, Any]] = []
        for name, candidate in found.items():
            provenance = _param_provenance(candidate)
            for conflict in candidate.get("conflicts") or []:
                conflict_sources = conflict.get("source") or []
                known_issues.append({
                    "kind": "conflicting_default",
                    "parameter": name,
                    "field": str(conflict.get("field") or "default"),
                    "values": list(conflict.get("values") or []),
                    "status": "candidate",
                    "provenance": provenance + _param_provenance({"sources": conflict_sources}),
                })
            if candidate.get("conflicts"):
                recommended_checks.append({
                    "kind": "resolve_conflicting_default",
                    "parameter": name,
                    "status": "candidate",
                    "provenance": provenance,
                })
            docs_evidence = candidate.get("docs_evidence") or []
            literature_evidence = candidate.get("literature_evidence") or []
            for target in (docs_evidence, literature_evidence):
                for item in target:
                    if not isinstance(item, dict):
                        continue
                    semantic_evidence.append({
                        "parameter": name,
                        "source_kind": str(item.get("source_kind") or ""),
                        "ref": str(item.get("ref") or ""),
                        "evidence_id": str(item.get("evidence_id") or ""),
                        "doc_version": str(item.get("doc_version") or ""),
                        "score": item.get("score"),
                    })
            has_docs = bool(docs_evidence)
            has_literature = bool(literature_evidence)
            if candidate.get("criticality") == "candidate" and not has_docs and not has_literature:
                rule_provenance = {
                    "source_kind": "inspection_rule",
                    "ref": "critical_parameter_without_evidence",
                }
                failure_modes.append({
                    "kind": "unsupported_critical_parameter",
                    "parameter": name,
                    "reason": "critical parameter has no docs or literature evidence",
                    "status": "candidate",
                    "provenance": provenance + [rule_provenance],
                })
                recommended_checks.append({
                    "kind": "collect_official_doc_evidence",
                    "parameter": name,
                    "status": "candidate",
                    "provenance": provenance + [rule_provenance],
                })
            elif candidate.get("criticality") == "candidate" and has_literature and not has_docs:
                recommended_checks.append({
                    "kind": "verify_critical_parameter_with_official_docs",
                    "parameter": name,
                    "status": "candidate",
                    "provenance": _evidence_provenance(literature_evidence) + provenance,
                })
        known_issues.extend(payload_known_issues)
        failure_modes.extend(payload_failure_modes)
        recommended_checks.extend(payload_recommended_checks)
        param_meta = {name: {
            "type": c.get("type"), "default": c.get("default"), "description": c.get("help") or "",
            "sources": c.get("sources") or [], "docs_evidence": c.get("docs_evidence") or [],
            "literature_evidence": c.get("literature_evidence") or [],
            "criticality": c.get("criticality"), "gate_policy": c.get("gate_policy"),
            "confidence": c.get("confidence"), "conflicts": c.get("conflicts") or [],
        } for name, c in found.items()}
        source_digests = [_source_digest(source) for source in sources if isinstance(source, dict)]
        memory = {
            "scheme": "tool_inspector_memory_v1",
            "semantic": semantic_evidence,
            "episodic": {
                "episode_id": _episode_id(tool_id, tool_version, code_digest, source_digests),
                "status": "draft_pending_review",
                "tool_id": tool_id,
                "tool_version": tool_version,
                "code_digest": code_digest,
                "source_digests": source_digests,
                "conflict_count": len(conflicts),
                "evidence_error_count": len(evidence_errors),
            },
            "procedural": [],
        }
        docs_snapshot = {
            "tool_id": tool_id,
            "tool_version": tool_version,
            "source": "rag_docs_literature",
            "evidence_digest": _semantic_digest(semantic_evidence),
        }
        return {
            "tool_id": tool_id, "tool_version": tool_version, "code_digest": code_digest,
            "params_schema": {name: {"type": c.get("type"), "default": c.get("default")} for name, c in found.items()},
            "param_meta": param_meta,
            "critical_parameters": [name for name, c in found.items() if c.get("criticality") == "candidate"],
            "gate_policy": {name: c.get("gate_policy") for name, c in found.items()},
            "docs_snapshot": docs_snapshot,
            "known_issues": known_issues, "failure_modes": failure_modes,
            "recommended_checks": recommended_checks, "validation_refs": validation_refs,
            "inspection": {
                "sources": sources, "conflicts": conflicts, "evidence_errors": evidence_errors,
                "memory": memory, "requires_human_review": True,
            },
        }
