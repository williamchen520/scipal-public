"""K4/S4.1: bind an approved ToolContract to a signed site job bundle."""

from __future__ import annotations

from typing import Any

from services.runtime.site_bundle import build_bundle, sign_bundle
from services.runtime.site_jobs import SiteJobRegistry
from services.runtime.tool_contracts import contract_body, contract_hash


class SiteContractBridgeError(ValueError):
    def __init__(self, message: str, code: str = "site_contract_bridge_error") -> None:
        super().__init__(message)
        self.code = code


def build_signed_contract_bundle(
    *, request: Any, contract: dict[str, Any], site_id: str, data_assets: list[dict[str, Any]],
    plan_hash: str, private_key: Any, output_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if contract.get("status") != "approved":
        raise SiteContractBridgeError("tool contract is not approved", "contract_not_approved")
    body = contract_body(contract)
    digest = str(contract.get("contract_hash") or "")
    if not digest or contract_hash(body) != digest:
        raise SiteContractBridgeError("tool contract hash mismatch", "contract_hash_mismatch")
    if str(request.workspace_id or "") == "":
        raise SiteContractBridgeError("run request workspace is required", "invalid_request")
    payload = build_bundle(
        request=request, site_id=site_id, data_assets=data_assets, plan_hash=plan_hash,
        output_contract=output_contract,
    )
    payload["tool_contract"] = {
        "contract_id": contract.get("contract_id"),
        "contract_hash": digest,
        "tool_id": contract.get("tool_id"),
        "tool_version": contract.get("tool_version"),
        "critical_parameters": list(body.get("critical_parameters") or []),
    }
    return sign_bundle(payload, private_key)


def enqueue_contract_run(
    registry: SiteJobRegistry, *, workspace_id: str, actor: str, site_id: str, request: Any,
    contract: dict[str, Any], data_assets: list[dict[str, Any]], plan_hash: str,
    private_key: Any, output_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if str(request.workspace_id or "") != str(workspace_id):
        raise SiteContractBridgeError("run workspace mismatch", "workspace_mismatch")
    bundle = build_signed_contract_bundle(
        request=request, contract=contract, site_id=site_id, data_assets=data_assets,
        plan_hash=plan_hash, private_key=private_key, output_contract=output_contract,
    )
    return registry.enqueue(workspace_id, actor, {"site_id": site_id, "bundle": bundle})
