"""Deterministic effective-parameter extraction from generated code."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from dataclasses import dataclass, replace
from typing import Any, Iterable

import yaml

CRITICAL_HINTS = (
    "threshold", "cutoff", "resolution", "min_", "max_", "min", "max",
    "reference", "genome", "build", "database", "model", "weights", "seed",
    "fdr", "alpha", "normalization", "batch", "pct_mito", "target_sum",
    "random_state", "n_comps", "n_neighbors", "n_pcs", "method",
)
RUNTIME_PARAMETER_NAMES = {
    "threads", "n_threads", "cpus", "cores", "queue", "timeout", "max_memory",
    "memory", "mem", "output", "output_path", "out", "outputs", "outdir",
    "out_dir", "log", "log_file", "log_level", "tmp", "tmp_dir", "temp",
    "temp_dir", "work_dir", "workdir", "scratch", "scratch_dir",
}
_MISSING = object()


class ParameterExtractionError(ValueError):
    def __init__(self, message: str, code: str = "parameter_extraction_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ExtractedParameter:
    name: str
    default: Any = None
    type: str = "string"
    source: str = "cli"
    file: str = ""
    line: int = 0
    help: str = ""
    required: bool = False
    critical: bool = False
    critical_reasons: tuple[str, ...] = ()
    hidden: bool = False
    origin: str = ""
    confidence: float = 1.0
    evidence_excerpt: str = ""
    unresolved: bool = False
    nullable: bool = False
    return_type: str = ""
    unresolved_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "default": self.default,
            "type": self.type,
            "source": self.source,
            "file": self.file,
            "line": self.line,
            "help": self.help,
            "required": self.required,
            "critical": self.critical,
            "critical_reasons": list(self.critical_reasons),
            "hidden": self.hidden,
            "origin": self.origin,
            "confidence": self.confidence,
            "evidence_excerpt": self.evidence_excerpt,
            "unresolved": self.unresolved,
            "nullable": self.nullable,
            "return_type": self.return_type,
            "unresolved_reason": self.unresolved_reason,
        }


@dataclass(frozen=True)
class ParameterExtraction:
    parameters: tuple[ExtractedParameter, ...] = ()
    critical_parameters: tuple[str, ...] = ()
    hidden_critical: tuple[str, ...] = ()
    unsupported_files: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "parameters": [item.to_dict() for item in self.parameters],
            "critical_parameters": list(self.critical_parameters),
            "hidden_critical": list(self.hidden_critical),
            "unsupported_files": list(self.unsupported_files),
        }


@dataclass(frozen=True)
class ParameterDigests:
    parameter_digest: str = ""
    critical_parameter_digest: str = ""
    runtime_parameter_digest: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "parameter_digest": self.parameter_digest,
            "critical_parameter_digest": self.critical_parameter_digest,
            "runtime_parameter_digest": self.runtime_parameter_digest,
        }


def _is_runtime_parameter(name: str) -> bool:
    normalized = name.strip().lower().replace("-", "_")
    return normalized in RUNTIME_PARAMETER_NAMES or normalized.endswith(
        ("_threads", "_outdir", "_out_dir", "_log_level", "_tmp_dir", "_work_dir")
    )


def _digest_records(records: list[dict[str, Any]]) -> str:
    payload = json.dumps(
        records,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def canonical_digest(value: Any) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def files_code_digest(files: Iterable[dict[str, Any]]) -> str:
    normalized = sorted(
        (
            {"path": str(item.get("path") or ""), "content": str(item.get("content") or "")}
            for item in files
        ),
        key=lambda item: item["path"],
    )
    return canonical_digest(normalized)


def environment_code_digest(environment: dict[str, Any] | None) -> str:
    return canonical_digest(environment or {})


def evidence_refs_digest(evidence_refs: Iterable[Any]) -> str:
    return canonical_digest(list(evidence_refs))


def parameter_digests(parameters: Iterable[dict[str, Any]]) -> ParameterDigests:
    """Hash effective parameters without volatile location/help text."""
    records = []
    for item in parameters:
        name = str(item.get("name") or "")
        if not name:
            continue
        records.append({
            "name": name,
            "value": item.get("default"),
            "type": str(item.get("type") or ""),
            "required": bool(item.get("required", False)),
            "critical": bool(item.get("critical", False)),
            "runtime": _is_runtime_parameter(name),
        })
    scientific = [
        {key: value for key, value in item.items() if key in {"name", "value", "type", "required"}}
        for item in records if not item["runtime"]
    ]
    critical = [
        {key: value for key, value in item.items() if key in {"name", "value", "type", "required"}}
        for item in records if item["critical"] and not item["runtime"]
    ]
    runtime = [
        {key: value for key, value in item.items() if key in {"name", "value", "type", "required"}}
        for item in records if item["runtime"]
    ]
    return ParameterDigests(
        parameter_digest=_digest_records(sorted(scientific, key=lambda item: item["name"])),
        critical_parameter_digest=_digest_records(sorted(critical, key=lambda item: item["name"])),
        runtime_parameter_digest=_digest_records(sorted(runtime, key=lambda item: item["name"])),
    )


def extraction_from_dicts(items: Iterable[dict[str, Any]]) -> ParameterExtraction:
    """Rehydrate a stored parameter_extraction without re-parsing source files."""
    parameters: list[ExtractedParameter] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        reasons = item.get("critical_reasons") or ()
        if isinstance(reasons, str):
            reasons = (reasons,)
        parameters.append(ExtractedParameter(
            name=name,
            default=item.get("default"),
            type=str(item.get("type") or "string"),
            source=str(item.get("source") or "cli"),
            file=str(item.get("file") or ""),
            line=int(item.get("line") or 0),
            help=str(item.get("help") or ""),
            required=bool(item.get("required", False)),
            critical=bool(item.get("critical", False)),
            critical_reasons=tuple(str(reason) for reason in reasons),
            hidden=bool(item.get("hidden", False)),
            origin=str(item.get("origin") or ""),
            confidence=float(item.get("confidence", 1.0)),
            evidence_excerpt=str(item.get("evidence_excerpt") or ""),
            unresolved=bool(item.get("unresolved", False)),
            nullable=bool(item.get("nullable", False)),
            return_type=str(item.get("return_type") or ""),
            unresolved_reason=str(item.get("unresolved_reason") or ""),
        ))
    return _result(parameters)


def compare_parameter_digests(
    stored: ParameterDigests | dict[str, Any],
    current: ParameterDigests | dict[str, Any],
) -> str:
    """Return current, stale, stale_warning, runtime_changed, or unknown."""
    left = stored.to_dict() if isinstance(stored, ParameterDigests) else dict(stored)
    right = current.to_dict() if isinstance(current, ParameterDigests) else dict(current)
    if not str(left.get("parameter_digest") or ""):
        return "unknown"
    if left.get("critical_parameter_digest") != right.get("critical_parameter_digest"):
        return "stale"
    if left.get("parameter_digest") != right.get("parameter_digest"):
        return "stale_warning"
    if left.get("runtime_parameter_digest") != right.get("runtime_parameter_digest"):
        return "runtime_changed"
    return "current"


def effective_parameter_digests(
    parameters: Iterable[Any],
    overrides: dict[str, Any] | None = None,
) -> ParameterDigests:
    """Apply run overrides to extracted parameter metadata before hashing."""
    values = dict(overrides or {})
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in parameters:
        record = item.to_dict() if hasattr(item, "to_dict") else dict(item)
        name = str(record.get("name") or "")
        if not name:
            continue
        if name in values:
            record["default"] = values[name]
        records.append(record)
        seen.add(name)
    for name, value in values.items():
        if name in seen:
            continue
        records.append({
            "name": str(name),
            "default": value,
            "type": type(value).__name__,
            "required": True,
            "critical": True,
        })
    return parameter_digests(records)


def unresolved_critical_parameters(parameters: Iterable[Any]) -> tuple[str, ...]:
    names: list[str] = []
    for item in parameters:
        record = item.to_dict() if hasattr(item, "to_dict") else dict(item)
        if record.get("critical") and record.get("unresolved"):
            name = str(record.get("name") or "")
            if name:
                names.append(name)
    return tuple(sorted(set(names)))


def unresolved_critical_from_patch(patch: str) -> tuple[str, ...]:
    try:
        data = json.loads(patch)
    except (TypeError, ValueError):
        return ()
    extraction = data.get("parameter_extraction") if isinstance(data, dict) else None
    parameters = extraction.get("parameters") if isinstance(extraction, dict) else []
    if not isinstance(parameters, list):
        return ()
    return unresolved_critical_parameters(parameters)


def _literal(value: ast.AST | None) -> Any:
    if value is None:
        return _MISSING
    try:
        return ast.literal_eval(value)
    except Exception:  # noqa: BLE001
        return _MISSING


def _critical_reasons(name: str) -> tuple[str, ...]:
    normalized = name.lower()
    return tuple(hint for hint in CRITICAL_HINTS if hint in normalized)


def _type_name(node: ast.AST | None, *, action: str = "") -> str:
    if action in {"store_true", "store_false"}:
        return "boolean"
    if isinstance(node, ast.Name):
        return {
            "int": "integer", "float": "number", "str": "string",
            "bool": "boolean",
        }.get(node.id, node.id)
    return "string"


def _extract_python(path: str, content: str) -> ParameterExtraction:
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        raise ParameterExtractionError(
            f"invalid Python syntax in {path}: {exc.msg}", "invalid_python_syntax"
        ) from exc
    parameters: list[ExtractedParameter] = []
    cli_names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "add_argument":
            continue
        flags = [
            item.value for item in node.args
            if isinstance(item, ast.Constant) and isinstance(item.value, str)
        ]
        if not flags:
            continue
        flag = next((item for item in flags if item.startswith("--")), flags[0])
        name = flag.lstrip("-").replace("-", "_")
        keywords = {item.arg: item.value for item in node.keywords if item.arg}
        dest = _literal(keywords.get("dest"))
        if isinstance(dest, str) and dest:
            name = dest
        if not name:
            continue
        action_node = keywords.get("action")
        action = action_node.value if isinstance(action_node, ast.Constant) and isinstance(action_node.value, str) else ""
        default = _literal(keywords.get("default"))
        if default is _MISSING:
            default = False if action == "store_true" else True if action == "store_false" else None
        help_value = _literal(keywords.get("help"))
        required_value = _literal(keywords.get("required"))
        reasons = _critical_reasons(name)
        parameters.append(ExtractedParameter(
            name=name,
            default=default,
            type=_type_name(keywords.get("type"), action=action),
            source="cli",
            file=path,
            line=node.lineno,
            help=help_value if isinstance(help_value, str) else "",
            required=bool(required_value) if required_value is not _MISSING else False,
            critical=bool(reasons),
            critical_reasons=reasons,
        ))
        cli_names.add(name)
    for node in tree.body:
        targets: list[str] = []
        value_node: ast.AST | None = None
        if isinstance(node, ast.Assign):
            targets = [target.id for target in node.targets if isinstance(target, ast.Name)]
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = [node.target.id]
            value_node = node.value
        if not targets:
            continue
        value = _literal(value_node)
        if value is _MISSING:
            continue
        for name in targets:
            reasons = _critical_reasons(name)
            if not reasons or name in cli_names:
                continue
            parameters.append(ExtractedParameter(
                name=name,
                default=value,
                type=type(value).__name__,
                source="constant",
                file=path,
                line=node.lineno,
                critical=True,
                critical_reasons=reasons,
                hidden=True,
            ))
    return _result(parameters)


def _parse_nextflow_value(raw: str) -> Any:
    value = raw.strip()
    lowered = value.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if lowered in {"null", "none"}:
        return None
    try:
        return ast.literal_eval(value)
    except Exception:  # noqa: BLE001
        return value


def _parse_scalar_text(raw: str) -> Any:
    value = raw.strip()
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if value.lower() in {"null", "none", "nil"}:
        return None
    if value.startswith(("'", '"')) and value.endswith(value[0]):
        return value[1:-1]
    try:
        return ast.literal_eval(value)
    except Exception:  # noqa: BLE001
        return value


def _extract_nextflow(path: str, content: str) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    pattern = re.compile(r"^\s*params\.([A-Za-z_]\w*)\s*=\s*(.+?)\s*$")
    for lineno, line in enumerate(content.splitlines(), 1):
        match = pattern.match(line)
        if not match:
            continue
        name = match.group(1)
        reasons = _critical_reasons(name)
        raw = match.group(2)
        value = _parse_nextflow_value(raw)
        parameters.append(ExtractedParameter(
            name=name,
            default=value,
            type=type(value).__name__,
            source="nextflow",
            file=path,
            line=lineno,
            critical=bool(reasons),
            critical_reasons=reasons,
        ))
    return _result(parameters)


def _extract_r(path: str, content: str) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    for lineno, line in enumerate(content.splitlines(), 1):
        if "make_option" not in line and "add_argument" not in line:
            continue
        flag = re.search(r"""["'](--[A-Za-z0-9_-]+)["']""", line)
        if not flag:
            continue
        name = flag.group(1).lstrip("-").replace("-", "_")
        type_match = re.search(r"""type\s*=\s*["']([^"']+)""", line, re.I)
        default_match = re.search(r"default\s*=\s*([^,)]+)", line, re.I)
        help_match = re.search(r"""help\s*=\s*["']([^"']*)""", line, re.I)
        reasons = _critical_reasons(name)
        default = _parse_scalar_text(default_match.group(1)) if default_match else None
        raw_type = type_match.group(1).lower() if type_match else ""
        parameters.append(ExtractedParameter(
            name=name,
            default=default,
            type={
                "integer": "integer", "int": "integer",
                "numeric": "number", "double": "number",
                "logical": "boolean", "character": "string",
            }.get(raw_type, raw_type or "string"),
            source="r",
            file=path,
            line=lineno,
            help=help_match.group(1) if help_match else "",
            critical=bool(reasons),
            critical_reasons=reasons,
        ))
    return _result(parameters)


def _extract_shell(path: str, content: str) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    pattern = re.compile(
        r"""^\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*["']?\$\{[A-Za-z_]\w*:?-(.*?)\}["']?\s*$"""
    )
    for lineno, line in enumerate(content.splitlines(), 1):
        match = pattern.match(line)
        if not match:
            continue
        name = match.group(1)
        reasons = _critical_reasons(name)
        parameters.append(ExtractedParameter(
            name=name,
            default=_parse_scalar_text(match.group(2)),
            type="string",
            source="shell",
            file=path,
            line=lineno,
            critical=bool(reasons),
            critical_reasons=reasons,
        ))
    return _result(parameters)


def _yaml_parameters(prefix: str, value: Any, path: str) -> list[ExtractedParameter]:
    if isinstance(value, dict):
        result: list[ExtractedParameter] = []
        for key, item in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            result.extend(_yaml_parameters(name, item, path))
        return result
    if isinstance(value, (list, tuple)):
        return []
    name = prefix
    reasons = _critical_reasons(name)
    return [ExtractedParameter(
        name=name,
        default=value,
        type=type(value).__name__,
        source="yaml",
        file=path,
        line=0,
        critical=bool(reasons),
        critical_reasons=reasons,
    )]


def _extract_yaml(path: str, content: str) -> ParameterExtraction:
    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise ParameterExtractionError(f"invalid YAML in {path}: {exc}", "invalid_yaml") from exc
    if not isinstance(data, dict):
        return _result([])
    return _result(_yaml_parameters("", data, path))


def _extract_snakemake(path: str, content: str) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    patterns = (
        (re.compile(r"""config\.get\(\s*["']([^"']+)["']\s*,\s*([^)]+)\)"""), False),
        (re.compile(r"""config\[\s*["']([^"']+)["']\s*\]"""), True),
    )
    for lineno, line in enumerate(content.splitlines(), 1):
        for pattern, required in patterns:
            for match in pattern.finditer(line):
                name = match.group(1)
                reasons = _critical_reasons(name)
                default = None
                if not required:
                    default = _parse_scalar_text(match.group(2))
                parameters.append(ExtractedParameter(
                    name=name,
                    default=default,
                    type=type(default).__name__ if default is not None else "string",
                    source="snakemake",
                    file=path,
                    line=lineno,
                    required=required,
                    critical=bool(reasons),
                    critical_reasons=reasons,
                ))
    return _result(parameters)


def _result(parameters: list[ExtractedParameter]) -> ParameterExtraction:
    enriched = [_enrich(item) for item in parameters]
    critical = tuple(item.name for item in enriched if item.critical)
    hidden = tuple(item.name for item in enriched if item.hidden and item.critical)
    return ParameterExtraction(
        parameters=tuple(enriched),
        critical_parameters=critical,
        hidden_critical=hidden,
    )


def _enrich(item: ExtractedParameter) -> ExtractedParameter:
    unresolved = item.unresolved or (item.default is None and item.required)
    confidence = (
        item.confidence
        if item.origin == "inferred"
        else 1.0 if item.default is not None else (0.5 if unresolved else 0.75)
    )
    evidence = item.evidence_excerpt or item.help or (
        f"{item.file}:{item.line}" if item.line else item.file
    )
    return replace(
        item,
        origin=item.origin or item.source,
        confidence=confidence,
        evidence_excerpt=evidence,
        unresolved=unresolved,
        nullable=item.nullable or item.default is None,
        return_type=item.return_type or item.type,
        unresolved_reason=(
            item.unresolved_reason
            or ("required_without_default" if unresolved else "")
        ),
    )


DOC_TYPE_NAMES = {
    "int": "integer", "integer": "integer",
    "float": "number", "number": "number", "double": "number",
    "str": "string", "string": "string", "text": "string",
    "bool": "boolean", "boolean": "boolean",
    "path": "string", "file": "string",
}
DOC_FLAG_RE = re.compile(r"--[A-Za-z0-9][A-Za-z0-9_-]*")
DOC_TYPE_RE = re.compile(
    r"\b(INT|INTEGER|FLOAT|NUMBER|STRING|TEXT|BOOL|BOOLEAN|PATH|FILE|DOUBLE|STR)\b",
    re.IGNORECASE,
)
DOC_DEFAULT_RE = re.compile(
    r"(?:default\s*[=:]\s*|\[default:\s*)([^\]\s,;]+)",
    re.IGNORECASE,
)
INFERRED_CONFIDENCE = 0.4


def _extract_inferred_text(path: str, content: str, source: str) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    for lineno, line in enumerate(content.splitlines(), 1):
        flag = DOC_FLAG_RE.search(line)
        if not flag:
            continue
        name = flag.group(0)[2:].replace("-", "_")
        type_match = DOC_TYPE_RE.search(line)
        type_name = DOC_TYPE_NAMES.get(
            type_match.group(1).lower(), "string",
        ) if type_match else "string"
        default_match = DOC_DEFAULT_RE.search(line)
        default = _parse_scalar_text(default_match.group(1)) if default_match else None
        reasons = _critical_reasons(name)
        parameters.append(ExtractedParameter(
            name=name,
            default=default,
            type=type_name,
            source=source,
            file=path,
            line=lineno,
            help="",
            evidence_excerpt=line.strip()[:200],
            critical=bool(reasons),
            critical_reasons=reasons,
            origin="inferred",
            confidence=INFERRED_CONFIDENCE,
            unresolved=default is None,
            unresolved_reason=(
                "inferred_without_default" if default is None else ""
            ),
        ))
    return _result(parameters)


def extract_inferred_from_text(
    text: str,
    *,
    path: str = "",
    source: str = "inferred",
) -> ParameterExtraction:
    """Parse parameter-like text from docs/PDF/LLM; never treat it as deterministic."""
    return _extract_inferred_text(path, text, source)


def extract_from_pdf_text(text: str, *, path: str = "") -> ParameterExtraction:
    return extract_inferred_from_text(text, path=path, source="pdf")


def extract_from_pdf(path: str) -> ParameterExtraction:
    try:
        import pymupdf as fitz
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise ParameterExtractionError(
            "PDF reader is unavailable", "pdf_reader_unavailable",
        ) from exc
    try:
        document = fitz.open(path)
    except Exception as exc:  # noqa: BLE001 - normalize reader errors
        raise ParameterExtractionError(
            f"cannot open PDF: {path}", "invalid_pdf",
        ) from exc
    try:
        text = "\n".join(page.get_text() for page in document)
    finally:
        document.close()
    return extract_from_pdf_text(text, path=path)


def extract_inferred_parameters(
    facts: Iterable[dict[str, Any]],
    *,
    source: str = "llm",
    confidence: float = INFERRED_CONFIDENCE,
) -> ParameterExtraction:
    """Normalize structured parameter facts produced by an LLM/PDF reader."""
    parameters: list[ExtractedParameter] = []
    capped = min(max(float(confidence), 0.0), INFERRED_CONFIDENCE)
    for index, fact in enumerate(facts, 1):
        if not isinstance(fact, dict):
            continue
        name = str(fact.get("name") or fact.get("flag") or "").strip().lstrip("-")
        if not name:
            raise ParameterExtractionError(
                "inferred parameter needs a name", "invalid_inferred_parameter",
            )
        default = fact.get("default") if "default" in fact else fact.get("value")
        reasons = _critical_reasons(name)
        fact_confidence = fact.get("confidence")
        item_confidence = capped if fact_confidence is None else min(
            max(float(fact_confidence), 0.0), INFERRED_CONFIDENCE,
        )
        parameters.append(ExtractedParameter(
            name=name,
            default=default,
            type=str(fact.get("type") or "string"),
            source=str(fact.get("source") or source),
            file=str(fact.get("path") or fact.get("file") or ""),
            line=int(fact.get("line") or index),
            help=str(fact.get("help") or ""),
            evidence_excerpt=str(fact.get("evidence_excerpt") or fact.get("evidence") or ""),
            required=bool(fact.get("required", False)),
            critical=bool(fact.get("critical", bool(reasons))),
            critical_reasons=reasons,
            origin="inferred",
            confidence=item_confidence,
            unresolved=(
                bool(fact.get("unresolved", default is None))
            ),
            unresolved_reason=str(
                fact.get("unresolved_reason")
                or ("inferred_without_default" if default is None else "")
            ),
        ))
    return _result(parameters)


def extract_from_files(files: Iterable[dict[str, Any]]) -> ParameterExtraction:
    parameters: list[ExtractedParameter] = []
    unsupported: list[str] = []
    for item in files:
        path = str(item.get("path") or "")
        content = str(item.get("content") or "")
        lower = path.lower()
        if lower.endswith(".py"):
            parameters.extend(_extract_python(path, content).parameters)
        elif lower.endswith((".nf", ".nextflow")):
            parameters.extend(_extract_nextflow(path, content).parameters)
        elif lower.endswith((".r", ".rmd")):
            parameters.extend(_extract_r(path, content).parameters)
        elif lower.endswith(".sh"):
            parameters.extend(_extract_shell(path, content).parameters)
        elif lower.endswith((".yaml", ".yml")):
            parameters.extend(_extract_yaml(path, content).parameters)
        elif lower.endswith(".smk") or lower.rsplit("/", 1)[-1] == "snakefile":
            parameters.extend(_extract_snakemake(path, content).parameters)
        elif lower.endswith((".md", ".txt", ".rst")):
            parameters.extend(extract_inferred_from_text(content, path=path, source="docs").parameters)
        elif lower.endswith((".c", ".cc", ".cpp", ".h", ".java", ".js", ".ts")):
            unsupported.append(path)
    result = _result(parameters)
    return ParameterExtraction(
        parameters=result.parameters,
        critical_parameters=result.critical_parameters,
        hidden_critical=result.hidden_critical,
        unsupported_files=tuple(unsupported),
    )


def extract_from_patch(patch: str) -> ParameterExtraction:
    data = json.loads(patch)
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, list):
        raise ParameterExtractionError("patch is not a proposal bundle", "invalid_patch_bundle")
    stored = data.get("parameter_extraction") if isinstance(data, dict) else None
    if isinstance(stored, dict) and isinstance(stored.get("parameters"), list):
        return extraction_from_dicts(stored["parameters"])
    return extract_from_files(files)
