"""E11 versioned external execution API contract."""

from __future__ import annotations

from typing import Any

from services.runtime.data_contracts import DataContractError, validate_contract

try:
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None  # type: ignore[assignment]

API_VERSION = "execution-api/v1"
API_MAJOR = 1
API_VERSION_ALIASES = {"v1": API_VERSION, "1": API_VERSION, "execution-api/v1": API_VERSION}

EXECUTION_REQUEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["api_version", "workspace_id", "run_id", "idempotency_key", "inputs"],
    "properties": {
        "api_version": {"type": "string"},
        "workspace_id": {"type": "string", "minLength": 1},
        "run_id": {"type": "string", "minLength": 1},
        "idempotency_key": {"type": "string", "minLength": 1},
        "site_id": {"type": "string"},
        "tool": {"type": "object"},
        "parameters": {"type": "object"},
        "output_contract": {
            "type": "object",
            "description": "Reserved; non-empty values are rejected by execution-api/v1.",
        },
        "trace_id": {"type": "string"},
        "priority": {
            "type": ["integer", "string"],
            "description": "Reserved; non-empty values are rejected by execution-api/v1.",
        },
        "inputs": {"type": "array", "minItems": 1, "items": {"type": "object"}},
    },
}

EXECUTION_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["api_version", "run_id", "status", "receipt"],
    "properties": {
        "api_version": {"type": "string"},
        "run_id": {"type": "string", "minLength": 1},
        "external_run_id": {"type": "string"},
        "correlation_id": {"type": "string"},
        "status": {
            "type": "string",
            "enum": [
                "queued", "running", "paused", "waiting_human",
                "completed", "failed", "cancelled",
            ],
        },
        "receipt": {"type": "object"},
        "artifacts": {"type": "array", "items": {"type": "object"}},
        "trace_id": {"type": "string"},
        "error": {"type": ["object", "string", "null"]},
    },
}


class ExecutionApiError(ValueError):
    def __init__(self, message: str, code: str = "invalid_execution_request") -> None:
        super().__init__(message)
        self.code = code


def _validate(instance: dict[str, Any], schema: dict[str, Any], code: str) -> None:
    if jsonschema is None:
        raise ExecutionApiError("jsonschema is unavailable", "jsonschema_unavailable")
    try:
        jsonschema.validate(instance=instance, schema=schema)
    except jsonschema.ValidationError as exc:
        raise ExecutionApiError(str(exc.message)[:500], code) from exc


def negotiate_api_version(version: str) -> str:
    raw = str(version or "").strip().lower()
    canonical = API_VERSION_ALIASES.get(raw, "")
    if not canonical:
        if raw.startswith("execution-api/v"):
            try:
                major = int(raw.rsplit("/v", 1)[1].split(".", 1)[0])
            except ValueError:
                major = 0
            if major != API_MAJOR:
                raise ExecutionApiError("unsupported execution API version", "unsupported_api_version")
        raise ExecutionApiError("unsupported execution API version", "unsupported_api_version")
    return canonical


def normalize_request(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ExecutionApiError("execution request must be an object")
    value = dict(payload)
    value["api_version"] = negotiate_api_version(str(value.get("api_version") or ""))
    return value


def migrate_request(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ExecutionApiError("execution request must be an object")
    value = dict(payload)
    if not value.get("api_version"):
        value["api_version"] = API_VERSION
    return validate_request(value)


def validate_request(payload: dict[str, Any]) -> dict[str, Any]:
    value = normalize_request(payload)
    _validate(value, EXECUTION_REQUEST_SCHEMA, "invalid_execution_request")
    ids: set[str] = set()
    for item in value.get("inputs") or []:
        try:
            validate_contract(item)
        except DataContractError as exc:
            raise ExecutionApiError(str(exc), "invalid_data_contract") from exc
        artifact_id = str(item.get("artifact_id") or "")
        if artifact_id:
            if artifact_id in ids:
                raise ExecutionApiError(f"duplicate input artifact_id: {artifact_id}", "duplicate_input")
            ids.add(artifact_id)
    return value


def validate_response(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ExecutionApiError("execution response must be an object")
    value = dict(payload)
    try:
        value["api_version"] = negotiate_api_version(str(value.get("api_version") or API_VERSION))
    except ExecutionApiError:
        raise
    _validate(value, EXECUTION_RESPONSE_SCHEMA, "invalid_execution_response")
    return value
