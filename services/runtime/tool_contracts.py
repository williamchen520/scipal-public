"""K1: Bio ToolContract model, hash and approval lifecycle."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.bio_cases import BioCaseRegistry

STATUSES = {"draft", "inspected", "in_review", "approved", "deprecated", "retired"}
CONTRACT_FIELDS = {
    "tool_id", "tool_version", "code_digest", "image_digest", "entrypoint",
    "license", "sbom", "docs_snapshot", "params_schema", "param_meta",
    "critical_parameters", "gate_policy", "notes", "known_issues",
    "failure_modes", "recommended_checks", "validation_refs",
}
EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible"}
IDEMPOTENCY_SUPPORT = {"none", "keyed", "provider"}
CANCEL_SEMANTICS = {"unsupported", "best_effort", "supported"}
EFFECT_FIELDS = {
    "effect_class", "idempotency_support", "idempotency_key_required",
    "receipt_schema", "cancel_semantics", "compensation_supported",
    "external_operation_id_field",
}


def contract_body(contract: dict[str, Any]) -> dict[str, Any]:
    body = contract.get("contract") if isinstance(contract, dict) else None
    return body if isinstance(body, dict) else (contract if isinstance(contract, dict) else {})


class ToolContractError(ValueError):
    def __init__(self, message: str, code: str = "tool_contract_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "updated_at", "approved_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    if "contract_json" in value:
        value["contract"] = value.pop("contract_json") or {}
    return value


def _json_obj(value: Any, name: str, *, allow_list: bool = False) -> Any:
    if value is None:
        return [] if allow_list else {}
    if allow_list and isinstance(value, list):
        return value
    if not isinstance(value, dict):
        raise ToolContractError(f"{name} must be an object" + (" or list" if allow_list else ""), "invalid_contract")
    return value


def _effect_fields(payload: dict[str, Any], *, required: bool) -> dict[str, Any]:
    missing = sorted(key for key in EFFECT_FIELDS if key not in payload)
    if required and missing:
        raise ToolContractError(
            "effect fields are required: " + ", ".join(missing),
            "effect_fields_required",
        )
    effect_class = str(payload.get("effect_class") or "").strip()
    if not effect_class:
        raise ToolContractError("effect_class is required", "invalid_effect_class")
    if effect_class not in EFFECT_CLASSES:
        raise ToolContractError(f"invalid effect_class: {effect_class!r}", "invalid_effect_class")
    idempotency_support = str(payload.get("idempotency_support") or "none").strip()
    if idempotency_support not in IDEMPOTENCY_SUPPORT:
        raise ToolContractError(
            f"invalid idempotency_support: {idempotency_support!r}",
            "invalid_idempotency_support",
        )
    cancel_semantics = str(payload.get("cancel_semantics") or "unsupported").strip()
    if cancel_semantics not in CANCEL_SEMANTICS:
        raise ToolContractError(
            f"invalid cancel_semantics: {cancel_semantics!r}",
            "invalid_cancel_semantics",
        )
    receipt_schema = payload.get("receipt_schema")
    if receipt_schema is None:
        receipt_schema = {}
    if not isinstance(receipt_schema, dict):
        raise ToolContractError("receipt_schema must be an object", "invalid_receipt_schema")
    return {
        "effect_class": effect_class,
        "idempotency_support": idempotency_support,
        "idempotency_key_required": bool(payload.get("idempotency_key_required", False)),
        "receipt_schema": receipt_schema,
        "cancel_semantics": cancel_semantics,
        "compensation_supported": bool(payload.get("compensation_supported", False)),
        "external_operation_id_field": str(payload.get("external_operation_id_field") or ""),
    }


def validate_contract(payload: dict[str, Any], *, require_effects: bool = False) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ToolContractError("contract must be an object", "invalid_contract")
    tool_id = str(payload.get("tool_id") or "").strip()
    tool_version = str(payload.get("tool_version") or "").strip()
    code_digest = str(payload.get("code_digest") or "").strip()
    if not tool_id or not tool_version or not code_digest:
        raise ToolContractError("tool_id, tool_version and code_digest are required", "invalid_contract")
    value = {key: payload.get(key) for key in CONTRACT_FIELDS}
    value["tool_id"] = tool_id
    value["tool_version"] = tool_version
    value["code_digest"] = code_digest
    value["image_digest"] = str(payload.get("image_digest") or "")
    value["entrypoint"] = str(payload.get("entrypoint") or "")
    value["license"] = str(payload.get("license") or "")
    value["notes"] = str(payload.get("notes") or "")
    for key in ("sbom", "docs_snapshot", "params_schema", "param_meta", "gate_policy"):
        value[key] = _json_obj(payload.get(key), key)
    for key in ("critical_parameters", "known_issues", "failure_modes", "recommended_checks", "validation_refs"):
        value[key] = _json_obj(payload.get(key), key, allow_list=True)
    # Legacy contracts without effect metadata keep their historical hash.
    if require_effects or any(key in payload for key in EFFECT_FIELDS):
        value.update(_effect_fields(payload, required=require_effects))
    return value


def contract_hash(payload: dict[str, Any]) -> str:
    value = validate_contract(payload)
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


class ToolContractRegistry:
    def get(self, workspace_id: str, contract_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_tool_contracts WHERE workspace_id=%s AND contract_id=%s",
                (workspace_id, contract_id),
            ).fetchone()
        return _row(row)

    def list(self, workspace_id: str, *, tool_id: str = "", status: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            clauses = ["workspace_id=%s"]
            params: list[Any] = [workspace_id]
            if tool_id:
                clauses.append("tool_id=%s")
                params.append(tool_id)
            if status:
                clauses.append("status=%s")
                params.append(status)
            rows = pg.execute(
                "SELECT * FROM bio_tool_contracts WHERE " + " AND ".join(clauses) + " ORDER BY created_at DESC",
                tuple(params),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def find_approved(self, workspace_id: str, tool_id: str, tool_version: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_tool_contracts WHERE workspace_id=%s AND tool_id=%s AND tool_version=%s AND status='approved' "
                "ORDER BY approved_at DESC NULLS LAST LIMIT 1",
                (workspace_id, tool_id, tool_version),
            ).fetchone()
        return _row(row)

    @staticmethod
    def validate_parameters(contract: dict[str, Any], parameters: dict[str, Any]) -> list[str]:
        """Validate run params against an approved contract; no inspector call."""
        if not isinstance(parameters, dict):
            raise ToolContractError("parameters must be an object", "invalid_parameters")
        body = contract_body(contract)
        schema = body.get("params_schema") or {}
        if not isinstance(schema, dict):
            raise ToolContractError("contract params_schema must be an object", "invalid_contract")
        unknown = sorted(set(parameters) - set(schema))
        if unknown:
            raise ToolContractError("unknown parameters: " + ", ".join(unknown), "unknown_parameter")
        expected_types = {
            "str": "string", "string": "string",
            "int": "integer", "integer": "integer",
            "float": "number", "number": "number",
            "bool": "boolean", "boolean": "boolean",
            "dict": "object", "object": "object",
            "list": "array", "array": "array",
        }
        for name, value in parameters.items():
            spec = schema.get(name) or {}
            if not isinstance(spec, dict):
                raise ToolContractError(f"invalid schema for parameter: {name}", "invalid_contract")
            raw_type = str(spec.get("type") or "string").strip().lower()
            expected = expected_types.get(raw_type, raw_type)
            checks = {
                "string": isinstance(value, str),
                "integer": isinstance(value, int) and not isinstance(value, bool),
                "number": isinstance(value, (int, float)) and not isinstance(value, bool),
                "boolean": isinstance(value, bool),
                "object": isinstance(value, dict),
                "array": isinstance(value, list),
            }
            if expected in checks and not checks[expected]:
                raise ToolContractError(f"parameter {name} must be {expected}", "invalid_parameter_type")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                for key, op in (("minimum", "min"), ("min", "min"), ("maximum", "max"), ("max", "max")):
                    limit = spec.get(key)
                    if isinstance(limit, (int, float)):
                        if op == "min" and value < limit:
                            raise ToolContractError(f"parameter {name} below {key}", "parameter_range")
                        if op == "max" and value > limit:
                            raise ToolContractError(f"parameter {name} above {key}", "parameter_range")
            enum = spec.get("enum")
            if isinstance(enum, list) and enum and value not in enum:
                raise ToolContractError(f"parameter {name} is not in allowed enum", "parameter_enum")
        return list(body.get("critical_parameters") or [])

    def resolve_for_run(self, workspace_id: str, tool: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any] | None:
        """Resolve an approved frozen contract for a run and validate params."""
        contract_id = str(tool.get("contract_id") or "").strip()
        contract_hash = str(tool.get("contract_hash") or "").strip()
        if not contract_id and not contract_hash:
            return None  # legacy tool without formal contract binding
        if not contract_id or not contract_hash:
            raise ToolContractError("tool must bind both contract_id and contract_hash", "contract_binding_incomplete")
        contract = self.get(workspace_id, contract_id)
        if contract is None:
            raise ToolContractError("tool contract not found", "contract_not_found")
        if contract.get("status") != "approved":
            raise ToolContractError("tool contract is not approved", "contract_not_approved")
        if str(contract.get("contract_hash") or "") != contract_hash:
            raise ToolContractError("tool contract_hash mismatch", "contract_hash_mismatch")
        self.validate_parameters(contract, parameters)
        return contract

    def create(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        value = validate_contract(payload, require_effects=True)
        digest = contract_hash(value)
        contract_id = str(payload.get("contract_id") or ("tc_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_tool_contracts "
                "(workspace_id,contract_id,tool_id,tool_version,contract_hash,status,code_digest,image_digest,"
                "contract_json,created_by) VALUES (%s,%s,%s,%s,%s,'draft',%s,%s,%s::jsonb,%s) "
                "ON CONFLICT (workspace_id,contract_id) DO NOTHING RETURNING *",
                (workspace_id, contract_id, value["tool_id"], value["tool_version"], digest,
                 value["code_digest"], value["image_digest"], json.dumps(value, ensure_ascii=False), actor),
            ).fetchone()
            pg.commit()
        if row is None:
            row = self.get(workspace_id, contract_id)
        return _row(row) or {}

    def submit(self, workspace_id: str, actor: str, contract_id: str) -> dict[str, Any]:
        contract = self.get(workspace_id, contract_id)
        if contract is None:
            raise ToolContractError("contract not found", "contract_not_found")
        if contract.get("status") not in {"draft", "inspected"}:
            raise ToolContractError("only draft/inspected contract can be submitted", "invalid_contract_status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_tool_contracts SET status='in_review', updated_at=now() "
                "WHERE workspace_id=%s AND contract_id=%s AND status IN ('draft','inspected') RETURNING *",
                (workspace_id, contract_id),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def approve(self, workspace_id: str, actor: str, contract_id: str, rationale: str = "") -> dict[str, Any]:
        contract = self.get(workspace_id, contract_id)
        if contract is None:
            raise ToolContractError("contract not found", "contract_not_found")
        if contract.get("status") == "approved":
            return contract
        if contract.get("status") != "in_review":
            raise ToolContractError("contract must be in_review before approval", "contract_not_in_review")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_tool_contracts SET status='approved', approved_by=%s, approved_at=now(), updated_at=now() "
                "WHERE workspace_id=%s AND contract_id=%s AND status='in_review' RETURNING *",
                (actor, workspace_id, contract_id),
            ).fetchone()
            pg.commit()
        review = BioCaseRegistry().add_review(workspace_id, actor, {
            "subject_type": "tool_contract",
            "subject_id": contract_id,
            "verdict": "supported",
            "next_action": rationale or "tool contract approved",
        })
        result = _row(row) or {}
        result["review"] = review
        return result

    def retire(self, workspace_id: str, actor: str, contract_id: str) -> dict[str, Any]:
        contract = self.get(workspace_id, contract_id)
        if contract is None:
            raise ToolContractError("contract not found", "contract_not_found")
        if contract.get("status") == "retired":
            return contract
        if contract.get("status") not in {"approved", "deprecated"}:
            raise ToolContractError("only approved/deprecated contract can be retired", "invalid_contract_status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_tool_contracts SET status='retired', updated_at=now() "
                "WHERE workspace_id=%s AND contract_id=%s AND status IN ('approved','deprecated') RETURNING *",
                (workspace_id, contract_id),
            ).fetchone()
            pg.commit()
        return _row(row) or contract

    def deprecate(self, workspace_id: str, actor: str, contract_id: str) -> dict[str, Any]:
        contract = self.get(workspace_id, contract_id)
        if contract is None:
            raise ToolContractError("contract not found", "contract_not_found")
        if contract.get("status") not in {"approved", "deprecated"}:
            raise ToolContractError("only approved contract can be deprecated", "invalid_contract_status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_tool_contracts SET status='deprecated', updated_at=now() "
                "WHERE workspace_id=%s AND contract_id=%s AND status='approved' RETURNING *",
                (workspace_id, contract_id),
            ).fetchone()
            pg.commit()
        return _row(row) or contract
