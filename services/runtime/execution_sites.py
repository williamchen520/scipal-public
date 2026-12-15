"""B1: execution site and data asset registry with locality admission.

This module is metadata/scheduling only. It does not execute jobs and does not
move data. SiteRunner execution starts in B2.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path

SITE_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{2,80}$")
DATA_ID_RE = re.compile(r"^data_[a-z0-9_.-]{4,80}$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
SITE_KINDS = {"workstation", "edge_lab", "instrument_pc", "server", "hpc"}
TRUST_ZONES = {"local", "lab", "hospital", "institutional", "cloud"}
RUNNER_KINDS = {"local", "nextflow", "slurm", "tes", "instrument"}
SITE_STATUSES = {"enrolling", "online", "degraded", "offline", "disabled"}
DATA_CLASSES = {"raw", "mixed", "public"}
ASSET_STATUSES = {"available", "quarantined", "retired"}
EGRESS_POLICIES = {"raw_never", "artifact_only", "public_only", "allow_by_policy"}
SITE_POLICIES = {"require", "prefer", "allow"}


class SiteRegistryError(ValueError):
    """Invalid site/data metadata or an admission denial."""

    def __init__(self, message: str, code: str = "policy_denied") -> None:
        super().__init__(message)
        self.code = code


def _list(value: Any, *, field_name: str) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise SiteRegistryError(f"{field_name} must be a list")
    return value


def _obj(value: Any, *, field_name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SiteRegistryError(f"{field_name} must be an object")
    return value


@dataclass(frozen=True)
class ExecutionSite:
    workspace_id: str
    site_id: str
    kind: str
    runner_kind: str
    trust_zone: str = "local"
    status: str = "online"
    capabilities: dict[str, Any] = field(default_factory=dict)
    data_mounts: list[dict[str, Any]] = field(default_factory=list)
    allowed_data_classes: list[str] = field(default_factory=lambda: ["public"])
    allowed_tool_ids: list[str] = field(default_factory=list)
    egress_policy: str = "artifact_only"

    def __post_init__(self) -> None:
        if not str(self.workspace_id or "").strip():
            raise SiteRegistryError("workspace_id is required")
        if not SITE_ID_RE.match(self.site_id or ""):
            raise SiteRegistryError("invalid site_id")
        if self.kind not in SITE_KINDS:
            raise SiteRegistryError("invalid site kind")
        if self.runner_kind not in RUNNER_KINDS:
            raise SiteRegistryError("invalid runner_kind")
        if self.trust_zone not in TRUST_ZONES:
            raise SiteRegistryError("invalid trust_zone")
        if self.status not in SITE_STATUSES:
            raise SiteRegistryError("invalid site status")
        if self.egress_policy not in EGRESS_POLICIES:
            raise SiteRegistryError("invalid egress_policy")
        classes = _list(self.allowed_data_classes, field_name="allowed_data_classes")
        if any(value not in DATA_CLASSES for value in classes):
            raise SiteRegistryError("invalid allowed_data_classes")
        if not isinstance(self.capabilities, dict):
            raise SiteRegistryError("capabilities must be an object")
        mounts = _list(self.data_mounts, field_name="data_mounts")
        if any(not isinstance(mount, dict) for mount in mounts):
            raise SiteRegistryError("data_mounts must contain objects")
        self_tools = _list(self.allowed_tool_ids, field_name="allowed_tool_ids")
        if any(not isinstance(tool, str) for tool in self_tools):
            raise SiteRegistryError("allowed_tool_ids must contain strings")

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "site_id": self.site_id,
            "kind": self.kind,
            "trust_zone": self.trust_zone,
            "runner_kind": self.runner_kind,
            "status": self.status,
            "capabilities": self.capabilities,
            "data_mounts": self.data_mounts,
            "allowed_data_classes": list(self.allowed_data_classes),
            "allowed_tool_ids": list(self.allowed_tool_ids),
            "egress_policy": self.egress_policy,
        }


@dataclass(frozen=True)
class DataAsset:
    workspace_id: str
    data_asset_id: str
    site_id: str
    path: str
    data_class: str
    sha256: str = ""
    size_bytes: int = 0
    uri: str = ""
    assay: str = ""
    organism: str = ""
    governance: dict[str, Any] = field(default_factory=dict)
    sample_metadata: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    lineage: dict[str, Any] = field(default_factory=dict)
    status: str = "available"

    def __post_init__(self) -> None:
        if not str(self.workspace_id or "").strip():
            raise SiteRegistryError("workspace_id is required")
        if not DATA_ID_RE.match(self.data_asset_id or ""):
            raise SiteRegistryError("invalid data_asset_id")
        if not str(self.site_id or "").strip():
            raise SiteRegistryError("site_id is required")
        if not str(self.path or "").strip():
            raise SiteRegistryError("path is required")
        if self.data_class not in DATA_CLASSES:
            raise SiteRegistryError("invalid data_class")
        if self.sha256 and not DIGEST_RE.match(self.sha256):
            raise SiteRegistryError("sha256 must be sha256:<64 hex> or empty")
        if int(self.size_bytes) < 0:
            raise SiteRegistryError("size_bytes must be non-negative")
        if self.status not in ASSET_STATUSES:
            raise SiteRegistryError("invalid data asset status")
        for value, name in ((self.governance, "governance"), (self.sample_metadata, "sample_metadata"),
                            (self.provenance, "provenance"), (self.lineage, "lineage")):
            if not isinstance(value, dict):
                raise SiteRegistryError(f"{name} must be an object")

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "data_asset_id": self.data_asset_id,
            "site_id": self.site_id,
            "path": self.path,
            "uri": self.uri,
            "sha256": self.sha256,
            "size_bytes": int(self.size_bytes),
            "data_class": self.data_class,
            "assay": self.assay,
            "organism": self.organism,
            "governance": self.governance,
            "sample_metadata": self.sample_metadata,
            "provenance": self.provenance,
            "lineage": self.lineage,
            "status": self.status,
        }


class SiteStore(Protocol):
    def save_site(self, site: ExecutionSite, *, actor: str) -> dict[str, Any]: ...
    def get_site(self, workspace_id: str, site_id: str) -> dict[str, Any] | None: ...
    def list_sites(self, workspace_id: str, kind: str = "") -> list[dict[str, Any]]: ...
    def save_data_asset(self, asset: DataAsset, *, actor: str) -> dict[str, Any]: ...
    def get_data_asset(self, workspace_id: str, data_asset_id: str) -> dict[str, Any] | None: ...
    def list_data_assets(self, workspace_id: str, site_id: str = "") -> list[dict[str, Any]]: ...


class PostgresSiteStore:
    @staticmethod
    def _row(row) -> dict[str, Any]:
        value = dict(row)
        for key in ("created_at", "updated_at", "last_heartbeat_at"):
            if value.get(key) is not None and hasattr(value[key], "isoformat"):
                value[key] = value[key].isoformat()
        for key in ("capabilities", "data_mounts", "allowed_data_classes", "allowed_tool_ids",
                    "governance", "sample_metadata", "provenance", "lineage"):
            if isinstance(value.get(key), str):
                value[key] = json.loads(value[key])
        return value

    def save_site(self, site: ExecutionSite, *, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO execution_sites "
                "(workspace_id,site_id,kind,trust_zone,runner_kind,status,capabilities,data_mounts,"
                "allowed_data_classes,allowed_tool_ids,egress_policy,last_heartbeat_at,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,now(),%s) "
                "ON CONFLICT (workspace_id,site_id) DO UPDATE SET "
                "kind=EXCLUDED.kind, trust_zone=EXCLUDED.trust_zone, runner_kind=EXCLUDED.runner_kind, "
                "status=EXCLUDED.status, capabilities=EXCLUDED.capabilities, data_mounts=EXCLUDED.data_mounts, "
                "allowed_data_classes=EXCLUDED.allowed_data_classes, allowed_tool_ids=EXCLUDED.allowed_tool_ids, "
                "egress_policy=EXCLUDED.egress_policy, last_heartbeat_at=now(), updated_at=now() "
                "RETURNING *",
                (
                    site.workspace_id, site.site_id, site.kind, site.trust_zone, site.runner_kind,
                    site.status, json.dumps(site.capabilities, ensure_ascii=False),
                    json.dumps(site.data_mounts, ensure_ascii=False),
                    json.dumps(site.allowed_data_classes, ensure_ascii=False),
                    json.dumps(site.allowed_tool_ids, ensure_ascii=False),
                    site.egress_policy, actor,
                ),
            ).fetchone()
            pg.commit()
        return self._row(row)

    def get_site(self, workspace_id: str, site_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM execution_sites WHERE workspace_id=%s AND site_id=%s",
                (workspace_id, site_id),
            ).fetchone()
        return self._row(row) if row else None

    def list_sites(self, workspace_id: str, kind: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            if kind:
                rows = pg.execute(
                    "SELECT * FROM execution_sites WHERE workspace_id=%s AND kind=%s ORDER BY site_id",
                    (workspace_id, kind),
                ).fetchall()
            else:
                rows = pg.execute(
                    "SELECT * FROM execution_sites WHERE workspace_id=%s ORDER BY site_id",
                    (workspace_id,),
                ).fetchall()
        return [self._row(row) for row in rows]

    def save_data_asset(self, asset: DataAsset, *, actor: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO data_assets "
                "(workspace_id,data_asset_id,site_id,path,uri,sha256,size_bytes,data_class,assay,organism,"
                "governance,sample_metadata,provenance,lineage,status,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s) "
                "ON CONFLICT (workspace_id,data_asset_id) DO UPDATE SET "
                "site_id=EXCLUDED.site_id, path=EXCLUDED.path, uri=EXCLUDED.uri, sha256=EXCLUDED.sha256, "
                "size_bytes=EXCLUDED.size_bytes, data_class=EXCLUDED.data_class, assay=EXCLUDED.assay, "
                "organism=EXCLUDED.organism, governance=EXCLUDED.governance, "
                "sample_metadata=EXCLUDED.sample_metadata, provenance=EXCLUDED.provenance, "
                "lineage=EXCLUDED.lineage, status=EXCLUDED.status, updated_at=now() RETURNING *",
                (
                    asset.workspace_id, asset.data_asset_id, asset.site_id, asset.path, asset.uri,
                    asset.sha256, asset.size_bytes, asset.data_class, asset.assay, asset.organism,
                    json.dumps(asset.governance, ensure_ascii=False),
                    json.dumps(asset.sample_metadata, ensure_ascii=False),
                    json.dumps(asset.provenance, ensure_ascii=False),
                    json.dumps(asset.lineage, ensure_ascii=False), asset.status, actor,
                ),
            ).fetchone()
            pg.commit()
        return self._row(row)

    def get_data_asset(self, workspace_id: str, data_asset_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM data_assets WHERE workspace_id=%s AND data_asset_id=%s",
                (workspace_id, data_asset_id),
            ).fetchone()
        return self._row(row) if row else None

    def list_data_assets(self, workspace_id: str, site_id: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            if site_id:
                rows = pg.execute(
                    "SELECT * FROM data_assets WHERE workspace_id=%s AND site_id=%s ORDER BY data_asset_id",
                    (workspace_id, site_id),
                ).fetchall()
            else:
                rows = pg.execute(
                    "SELECT * FROM data_assets WHERE workspace_id=%s ORDER BY data_asset_id",
                    (workspace_id,),
                ).fetchall()
        return [self._row(row) for row in rows]


class SiteRegistry:
    def __init__(self, store: SiteStore | None = None) -> None:
        self.store = store or PostgresSiteStore()

    def register_site(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        site = ExecutionSite(
            workspace_id=workspace_id,
            site_id=str(payload.get("site_id") or ("site_" + uuid.uuid4().hex[:12])),
            kind=str(payload.get("kind") or "workstation"),
            runner_kind=str(payload.get("runner_kind") or "local"),
            trust_zone=str(payload.get("trust_zone") or "local"),
            status=str(payload.get("status") or "online"),
            capabilities=_obj(payload.get("capabilities"), field_name="capabilities"),
            data_mounts=_list(payload.get("data_mounts"), field_name="data_mounts"),
            allowed_data_classes=_list(
                payload.get("allowed_data_classes", ["public"]), field_name="allowed_data_classes"
            ),
            allowed_tool_ids=_list(payload.get("allowed_tool_ids"), field_name="allowed_tool_ids"),
            egress_policy=str(payload.get("egress_policy") or "artifact_only"),
        )
        return self.store.save_site(site, actor=actor)

    def get_site(self, workspace_id: str, site_id: str) -> dict[str, Any] | None:
        return self.store.get_site(workspace_id, site_id)

    def list_sites(self, workspace_id: str, kind: str = "") -> list[dict[str, Any]]:
        return self.store.list_sites(workspace_id, kind=kind)

    def register_data_asset(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        asset = DataAsset(
            workspace_id=workspace_id,
            data_asset_id=str(payload.get("data_asset_id") or ("data_" + uuid.uuid4().hex[:16])),
            site_id=str(payload.get("site_id") or ""),
            path=str(payload.get("path") or ""),
            data_class=str(payload.get("data_class") or "raw"),
            sha256=str(payload.get("sha256") or ""),
            size_bytes=int(payload.get("size_bytes") or 0),
            uri=str(payload.get("uri") or ""),
            assay=str(payload.get("assay") or ""),
            organism=str(payload.get("organism") or ""),
            governance=_obj(payload.get("governance"), field_name="governance"),
            sample_metadata=_obj(payload.get("sample_metadata"), field_name="sample_metadata"),
            provenance=_obj(payload.get("provenance"), field_name="provenance"),
            lineage=_obj(payload.get("lineage"), field_name="lineage"),
            status=str(payload.get("status") or "available"),
        )
        site = self.store.get_site(workspace_id, asset.site_id)
        if site is None:
            raise SiteRegistryError("data asset site is not registered in this workspace", "site_unavailable")
        if site.get("status") == "disabled":
            raise SiteRegistryError("data asset site is disabled", "site_unavailable")
        return self.store.save_data_asset(asset, actor=actor)

    def get_data_asset(self, workspace_id: str, data_asset_id: str) -> dict[str, Any] | None:
        return self.store.get_data_asset(workspace_id, data_asset_id)

    def list_data_assets(self, workspace_id: str, site_id: str = "") -> list[dict[str, Any]]:
        return self.store.list_data_assets(workspace_id, site_id=site_id)

    def schedule(self, workspace_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        asset_ids = [str(value) for value in _list(payload.get("data_asset_ids"), field_name="data_asset_ids")]
        assets = []
        for asset_id in asset_ids:
            asset = self.store.get_data_asset(workspace_id, asset_id)
            if asset is None:
                raise SiteRegistryError("data asset not found in this workspace", "data_locality_denied")
            assets.append(asset)
        sites = self.store.list_sites(workspace_id)
        selected = choose_site(
            assets=assets,
            sites=sites,
            policy=str(payload.get("site_policy") or "allow"),
            target_site_id=str(payload.get("site_id") or ""),
            tool_id=str(payload.get("tool_id") or ""),
            runner_kind=str(payload.get("runner_kind") or ""),
        )
        return {
            "site": selected,
            "policy": str(payload.get("site_policy") or "allow"),
            "data_asset_ids": asset_ids,
            "data_sites": sorted({str(asset.get("site_id") or "") for asset in assets}),
        }


def choose_site(
    *,
    assets: list[dict[str, Any]],
    sites: list[dict[str, Any]],
    policy: str = "allow",
    target_site_id: str = "",
    tool_id: str = "",
    runner_kind: str = "",
) -> dict[str, Any]:
    """Choose one compatible site from metadata; never transfers data."""
    if policy not in SITE_POLICIES:
        raise SiteRegistryError("invalid site_policy", "policy_denied")
    by_id = {str(site.get("site_id") or ""): site for site in sites}
    asset_sites = sorted({str(asset.get("site_id") or "") for asset in assets})
    if len(asset_sites) > 1:
        raise SiteRegistryError("data assets are split across sites", "data_locality_denied")
    if target_site_id and target_site_id not in by_id:
        raise SiteRegistryError("target site is not registered", "site_unavailable")
    if policy == "require":
        if not target_site_id:
            raise SiteRegistryError("require policy needs site_id", "policy_denied")
        if asset_sites and target_site_id not in asset_sites:
            raise SiteRegistryError("raw/data asset locality blocks the target site", "data_locality_denied")
        candidates = [target_site_id]
    elif policy == "prefer":
        if target_site_id and (not asset_sites or target_site_id in asset_sites):
            candidates = [target_site_id]
        else:
            candidates = asset_sites or sorted(by_id)
    else:
        candidates = asset_sites or sorted(by_id)
    if not candidates:
        raise SiteRegistryError("no execution site is available", "site_unavailable")
    denials: list[tuple[str, str]] = []
    for site_id in candidates:
        site = by_id.get(site_id)
        if site is None:
            denials.append(("site_unavailable", "site not registered"))
            continue
        if site.get("status") != "online":
            denials.append(("site_unavailable", "site is not online"))
            continue
        allowed_classes = site.get("allowed_data_classes") or []
        if any(str(asset.get("data_class") or "") not in allowed_classes for asset in assets):
            denials.append(("data_class_denied", "site does not allow the data class"))
            continue
        if tool_id:
            allowed_tools = site.get("allowed_tool_ids") or []
            if allowed_tools and tool_id not in allowed_tools:
                denials.append(("site_allowlist_denied", "tool is not allowed on the site"))
                continue
        if runner_kind and site.get("runner_kind") != runner_kind:
            denials.append(("policy_denied", "site runner_kind does not match"))
            continue
        return site
    code, message = denials[0] if denials else ("site_unavailable", "no compatible site")
    raise SiteRegistryError(message, code)
