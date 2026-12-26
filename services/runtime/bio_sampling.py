"""S2: stratified sampling plans and manifests."""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import json
import uuid
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.bio_workflow import VALIDATION_TIERS
from services.runtime.execution_sites import SiteRegistry


class SamplingError(ValueError):
    def __init__(self, message: str, code: str = "sampling_error") -> None:
        super().__init__(message)
        self.code = code


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at",):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    if "strata_json" in value:
        value["strata"] = value.pop("strata_json") or {}
    return value


def _tier(value: Any) -> str:
    tier = str(value or "L1").strip().upper()
    if tier not in VALIDATION_TIERS:
        raise SamplingError("invalid validation tier", "invalid_validation_tier")
    return tier


class SamplingRegistry:
    def create_plan(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        case_id = str(payload.get("case_id") or "").strip()
        if not case_id or BioCaseRegistry().get_case(workspace_id, case_id) is None:
            raise SamplingError("case not found", "case_not_found")
        asset_id = str(payload.get("source_data_asset_id") or "").strip()
        asset = SiteRegistry().get_data_asset(workspace_id, asset_id) if asset_id else None
        if asset is None:
            raise SamplingError("source data asset not found", "data_asset_not_found")
        tier = _tier(payload.get("tier"))
        strata = payload.get("strata") or {}
        if not isinstance(strata, (dict, list)):
            raise SamplingError("strata must be an object or list", "invalid_strata")
        plan_id = str(payload.get("sampling_plan_id") or ("sp_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_sampling_plans "
                "(workspace_id,sampling_plan_id,case_id,source_data_asset_id,tier,strata_json,seed,method,n_min,fraction,"
                "sampler_code_digest,status,created_by) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,'active',%s) "
                "ON CONFLICT (workspace_id,sampling_plan_id) DO NOTHING RETURNING *",
                (workspace_id, plan_id, case_id, asset_id, tier, json.dumps(strata, ensure_ascii=False),
                 int(payload.get("seed") or 0), str(payload.get("method") or "stratified"),
                 int(payload.get("n_min") or 0), float(payload.get("fraction") or 0),
                 str(payload.get("sampler_code_digest") or ""), actor),
            ).fetchone()
            pg.commit()
        if row is None:
            row = self.get_plan(workspace_id, plan_id)
        return _row(row) or {}

    def get_plan(self, workspace_id: str, sampling_plan_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_sampling_plans WHERE workspace_id=%s AND sampling_plan_id=%s",
                (workspace_id, sampling_plan_id),
            ).fetchone()
        return _row(row)

    def list_plans(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_sampling_plans WHERE workspace_id=%s AND case_id=%s ORDER BY created_at DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def create_manifest(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        plan = self.get_plan(workspace_id, str(payload.get("sampling_plan_id") or ""))
        if plan is None:
            raise SamplingError("sampling plan not found", "sampling_plan_not_found")
        asset_id = str(payload.get("source_data_asset_id") or plan.get("source_data_asset_id") or "")
        asset = SiteRegistry().get_data_asset(workspace_id, asset_id) if asset_id else None
        if asset is None:
            raise SamplingError("source data asset not found", "data_asset_not_found")
        manifest_id = str(payload.get("sampling_manifest_id") or ("sm_" + uuid.uuid4().hex[:16]))
        selected_count = int(payload.get("selected_count") or 0)
        selected_ids_hash = str(payload.get("selected_ids_hash") or "").strip()
        if selected_count <= 0 or not selected_ids_hash:
            raise SamplingError("selected_count and selected_ids_hash are required", "invalid_sampling_manifest")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_sampling_manifests "
                "(workspace_id,sampling_manifest_id,sampling_plan_id,case_id,source_data_asset_id,tier,site_id,"
                "selected_count,selected_ids_hash,source_hash,data_class,manifest_artifact_ref,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (workspace_id,sampling_manifest_id) DO NOTHING RETURNING *",
                (workspace_id, manifest_id, plan["sampling_plan_id"], plan["case_id"], asset_id,
                 str(payload.get("tier") or plan.get("tier") or "L1"),
                 str(asset.get("site_id") or ""), selected_count, selected_ids_hash,
                 str(payload.get("source_hash") or ""), str(asset.get("data_class") or "raw"),
                 str(payload.get("manifest_artifact_ref") or ""), actor),
            ).fetchone()
            pg.commit()
        if row is None:
            row = self.get_manifest(workspace_id, manifest_id)
        return _row(row) or {}

    def get_manifest(self, workspace_id: str, sampling_manifest_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_sampling_manifests WHERE workspace_id=%s AND sampling_manifest_id=%s",
                (workspace_id, sampling_manifest_id),
            ).fetchone()
        return _row(row)

    def list_manifests(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_sampling_manifests WHERE workspace_id=%s AND case_id=%s ORDER BY created_at DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]
