"""S1.0: workflow contract validation and parameter-impact calculation."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any

EXECUTION_MODES = {"straight_through", "stepwise", "staged"}
VALIDATION_TIERS = {"L0", "L1", "L2", "L3"}
GATE_POLICIES = {"none", "checkpoint", "review_after", "approve_before"}


class WorkflowContractError(ValueError):
    def __init__(self, message: str, code: str = "invalid_workflow_contract") -> None:
        super().__init__(message)
        self.code = code


def validate_contract(contract: Any) -> dict[str, Any]:
    if not isinstance(contract, dict):
        raise WorkflowContractError("workflow contract must be an object")
    value = copy.deepcopy(contract)
    mode = str(value.get("mode") or "straight_through")
    if mode not in EXECUTION_MODES:
        raise WorkflowContractError("invalid execution mode", "invalid_workflow_mode")
    value["mode"] = mode
    nodes = value.get("nodes")
    edges = value.get("edges") or []
    if not isinstance(nodes, list) or not nodes:
        raise WorkflowContractError("workflow nodes are required")
    if not isinstance(edges, list):
        raise WorkflowContractError("workflow edges must be a list")
    ids: set[str] = set()
    for node in nodes:
        if not isinstance(node, dict):
            raise WorkflowContractError("node must be an object")
        node_id = str(node.get("node_id") or "").strip()
        if not node_id:
            raise WorkflowContractError("each node needs node_id")
        if node_id in ids:
            raise WorkflowContractError("duplicate node_id", "duplicate_node")
        ids.add(node_id)
        node["node_id"] = node_id
        if not str(node.get("code_release_id") or "").strip():
            raise WorkflowContractError("node needs code_release_id", "code_release_required")
        if not str(node.get("code_digest") or "").strip():
            raise WorkflowContractError("node needs code_digest", "code_digest_required")
        if not str(node.get("entrypoint") or "").strip():
            raise WorkflowContractError("node needs entrypoint", "entrypoint_required")
        params = node.get("params_schema") or {}
        if not isinstance(params, dict):
            raise WorkflowContractError("params_schema must be an object", "invalid_params_schema")
        node["params_schema"] = params
        gate = str(node.get("gate_policy") or "none")
        if gate not in GATE_POLICIES:
            raise WorkflowContractError("invalid gate_policy", "invalid_gate_policy")
        node["gate_policy"] = gate
        checkpoint = node.get("checkpoint", False)
        if not isinstance(checkpoint, bool):
            raise WorkflowContractError("checkpoint must be a boolean", "invalid_checkpoint")
        node["checkpoint"] = checkpoint
    for edge in edges:
        if not isinstance(edge, dict):
            raise WorkflowContractError("edge must be an object")
        if str(edge.get("from") or "") not in ids or str(edge.get("to") or "") not in ids:
            raise WorkflowContractError("edge references an unknown node", "dangling_edge")
    value["edges"] = edges
    _topological_order(nodes, edges)
    return value


def _topological_order(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[str]:
    order = [str(node["node_id"]) for node in nodes]
    incoming = {node_id: 0 for node_id in order}
    outgoing = {node_id: [] for node_id in order}
    for edge in edges:
        source = str(edge.get("from") or "")
        target = str(edge.get("to") or "")
        outgoing[source].append(target)
        incoming[target] += 1
    ready = [node_id for node_id in order if incoming[node_id] == 0]
    result: list[str] = []
    while ready:
        current = ready.pop(0)
        result.append(current)
        for target in outgoing[current]:
            incoming[target] -= 1
            if incoming[target] == 0:
                ready.append(target)
    if len(result) != len(order):
        raise WorkflowContractError("workflow contains a cycle", "workflow_cycle")
    return result


def contract_hash(contract: dict[str, Any]) -> str:
    value = validate_contract(contract)
    body = {key: item for key, item in value.items() if key != "contract_hash"}
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def resolve_planned_workflow_contract(
    planned: Any,
    expected_hash: str = "",
) -> dict[str, Any]:
    """Resolve and verify the workflow contract stored on a run."""
    if isinstance(planned, str) and planned.strip():
        try:
            planned = json.loads(planned)
        except ValueError as exc:
            raise WorkflowContractError("planned_json is not valid JSON", "invalid_planned_json") from exc
    if not isinstance(planned, dict):
        raise WorkflowContractError("planned_json must be an object", "invalid_planned_json")
    candidate = planned.get("workflow_contract")
    if candidate is None:
        tool_contract = planned.get("tool_contract")
        if isinstance(tool_contract, dict) and "nodes" in tool_contract:
            candidate = tool_contract
    if not candidate:
        raise WorkflowContractError(
            "planned_json.workflow_contract is required",
            "workflow_contract_required",
        )
    value = validate_contract(candidate)
    digest = contract_hash(value)
    expected = str(expected_hash or planned.get("workflow_contract_hash") or "")
    if expected and expected != digest:
        raise WorkflowContractError(
            "workflow contract hash does not match planned contract",
            "workflow_contract_hash_mismatch",
        )
    return value


@dataclass(frozen=True)
class ActionUnit:
    unit_id: str
    version: str
    node_id: str
    code_release_id: str
    code_digest: str
    entrypoint: str
    params_schema: dict[str, Any]
    gate_policy: str
    checkpoint: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "version": self.version,
            "node_id": self.node_id,
            "code_release_id": self.code_release_id,
            "code_digest": self.code_digest,
            "entrypoint": self.entrypoint,
            "params_schema": copy.deepcopy(self.params_schema),
            "gate_policy": self.gate_policy,
            "checkpoint": self.checkpoint,
        }


def action_units(contract: dict[str, Any]) -> tuple[ActionUnit, ...]:
    """Adapt workflow nodes to explicit, contract-versioned Action Units."""
    value = validate_contract(contract)
    version = contract_hash(value)
    return tuple(
        ActionUnit(
            unit_id=f"{version}:{node['node_id']}",
            version=version,
            node_id=str(node["node_id"]),
            code_release_id=str(node.get("code_release_id") or ""),
            code_digest=str(node.get("code_digest") or ""),
            entrypoint=str(node.get("entrypoint") or ""),
            params_schema=copy.deepcopy(node.get("params_schema") or {}),
            gate_policy=str(node.get("gate_policy") or "none"),
            checkpoint=bool(node.get("checkpoint", False)),
        )
        for node in value["nodes"]
    )


def affected_nodes(contract: dict[str, Any], changed_params: set[str] | list[str] | tuple[str, ...]) -> list[str]:
    value = validate_contract(contract)
    changed = {str(item) for item in changed_params if str(item)}
    if not changed:
        return []
    nodes = value["nodes"]
    edges = value["edges"]
    roots = {str(node["node_id"]) for node in nodes if set((node.get("params_schema") or {}).keys()) & changed}
    if not roots:
        return []
    outgoing = {str(node["node_id"]): [] for node in nodes}
    for edge in edges:
        outgoing[str(edge["from"])].append(str(edge["to"]))
    affected = set(roots)
    queue = list(roots)
    while queue:
        current = queue.pop()
        for target in outgoing.get(current, []):
            if target not in affected:
                affected.add(target)
                queue.append(target)
    return [node_id for node_id in _topological_order(nodes, edges) if node_id in affected]
