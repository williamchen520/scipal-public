"""B9: deterministic acceptance scenarios for the bio agent stack."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

from services.agents.bio_code import (
    CodeAuthoringRequest,
    CodeRepairRequest,
    LocalCodeAuthoringProvider,
    build_code_authoring_provider,
)
from services.evidence.ref import EvidenceRef
from services.experiments.tool_registry import ToolRegistry
from services.harness.evaluator import evaluate
from services.runtime.bio_cases import plan_hash, validate_graph
from services.runtime.bio_evidence import build_computed_from_run
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.execution_sites import SiteRegistryError, choose_site
from services.runtime.tool_releases import ToolReleaseRegistry, require_runnable_tool


class _Tools:
    def __init__(self):
        self.items = {}

    def save(self, workspace_id, spec, *, actor=""):
        row = spec.to_dict()
        self.items[(workspace_id, spec.tool_id, spec.version)] = row
        return row

    def get(self, workspace_id, tool_id, version):
        return self.items.get((workspace_id, tool_id, version))

    def list(self, workspace_id, status=""):
        return [v for (ws, _id, _ver), v in self.items.items() if ws == workspace_id]


class _Derivations:
    def get_derivation(self, workspace_id, derivation_id):
        if derivation_id != "deriv_accept":
            return None
        return {
            "derivation_id": "deriv_accept",
            "base_snapshot_id": "snap_accept",
            "base_tool_release": "scanpy@1.10.0",
            "test_status": "passed",
            "tests": [{"name": "acceptance", "status": "passed"}],
            "sbom": {"bomFormat": "CycloneDX", "components": []},
            "status": "candidate",
            "patch_hash": "sha256:" + "e" * 64,
        }

    def freeze_derivation(self, workspace_id, actor, derivation_id):
        row = self.get_derivation(workspace_id, derivation_id)
        if row:
            row["status"] = "approved"
        return row or {}


class _Workspaces:
    def __init__(self):
        self.items = {}

    def save_workspace(self, workspace, actor):
        row = workspace.to_dict()
        self.items[(workspace.workspace_id, workspace.code_workspace_id)] = row
        return row

    def get_workspace(self, workspace_id, code_workspace_id):
        return self.items.get((workspace_id, code_workspace_id))

    def list_workspaces(self, workspace_id):
        return [v for (ws, _id), v in self.items.items() if ws == workspace_id]

    def save_derivation(self, derivation, actor):
        row = derivation.to_dict()
        self.items[(derivation.workspace_id, derivation.derivation_id)] = row
        return row

    def get_derivation(self, workspace_id, derivation_id):
        return self.items.get((workspace_id, derivation_id))


class _Approvals:
    def use(self, *args, **kwargs):
        return None


def _check(checks: list[dict], check_id: str, ok: bool, detail: str = "") -> None:
    checks.append({"id": check_id, "ok": bool(ok), "detail": detail})


def _local_code_authoring_checks(checks: list[dict]) -> None:
    hits = [{
        "unit_id": "u1",
        "symbol_name": "normalize",
        "path": "src/a.py",
        "start_line": 1,
        "end_line": 2,
        "snippet": "def normalize(x):\n    return x",
        "ref": "v1",
        "package_version": "1.0",
    }]
    completion = json.dumps({
        "summary": "adds normalize",
        "files": [{
            "path": "src/a.py",
            "content": "def normalize(x):\n    return x\n",
        }],
        "citations": ["E1"],
    })
    with mock.patch.dict(
        os.environ,
        {"SCIPAL_BIO_CODE_PROVIDER": "", "SCIPAL_DSH_ACP_COMMAND": ""},
    ):
        provider = build_code_authoring_provider(
            lambda query, top_k: hits,
            lambda system, user: completion,
        )
    _check(
        checks,
        "local_code_provider_default",
        isinstance(provider, LocalCodeAuthoringProvider)
        and provider.provider == "local_model",
        "local code authoring selected without DSH configuration",
    )
    proposal = provider.propose(CodeAuthoringRequest(
        task="add normalize",
        target_paths=("src/a.py",),
    ))
    _check(
        checks,
        "local_code_proposal",
        proposal.status == "proposed"
        and proposal.provider == "local_model"
        and proposal.files[0]["path"] == "src/a.py",
        "local provider proposes code without DSH",
    )
    repair = provider.repair(CodeRepairRequest(
        task="fix normalize",
        logs="TypeError: x is None",
        target_paths=("src/a.py",),
    ))
    _check(
        checks,
        "local_code_repair",
        repair.status == "proposed"
        and "Failure logs:" in repair.task
        and repair.files[0]["path"] == "src/a.py",
        "local provider repairs code without DSH",
    )


def run_scenarios() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    sites = [
        {"site_id": "site_local", "status": "online", "runner_kind": "local",
         "allowed_data_classes": ["raw", "public"], "allowed_tool_ids": ["flow.qc@1.0.0"]},
        {"site_id": "site_server", "status": "online", "runner_kind": "local",
         "allowed_data_classes": ["public"], "allowed_tool_ids": []},
    ]
    assets = [{"data_asset_id": "data_accept", "site_id": "site_local", "data_class": "raw"}]
    try:
        selected = choose_site(assets=assets, sites=sites, policy="allow")
        _check(checks, "site_locality", selected.get("site_id") == "site_local", "raw asset stays at data site")
    except SiteRegistryError as exc:
        _check(checks, "site_locality", False, exc.code)
    try:
        choose_site(assets=assets, sites=sites, policy="require", target_site_id="site_server")
        _check(checks, "no_raw_cross_site", False, "cross-site raw schedule unexpectedly allowed")
    except SiteRegistryError as exc:
        _check(checks, "no_raw_cross_site", exc.code == "data_locality_denied", exc.code)

    graph = {"nodes": [{"node_id": "qc"}, {"node_id": "review"}], "edges": [{"from": "qc", "to": "review"}]}
    try:
        validate_graph(graph)
        stable = plan_hash(graph) == plan_hash({"edges": graph["edges"], "nodes": graph["nodes"]})
        changed = plan_hash(graph) != plan_hash({**graph, "nodes": [{"node_id": "qc"}]})
        _check(checks, "plan_hash", stable and changed, "stable canonical hash; edit changes hash")
    except Exception as exc:  # noqa: BLE001
        _check(checks, "plan_hash", False, str(exc))

    with tempfile.TemporaryDirectory() as tmp:
        workspaces = CodeWorkspaceRegistry(_Workspaces(), root=tmp)
        workspace = workspaces.create_workspace("ws_accept", "accept", {"base_snapshot_id": "snap_accept"})
        derivation = workspaces.create_derivation("ws_accept", "accept", workspace["code_workspace_id"],
                                                  {"patch": "--- a\n+++ b\n+x\n", "test_status": "not_run",
                                                   "sbom": {"bomFormat": "CycloneDX"}})
        _check(checks, "code_derivation_candidate", derivation.get("status") == "candidate",
               "CodeWorkspace records candidate derivation")
        tools = ToolRegistry(_Tools())
        releases = ToolReleaseRegistry(tools, _Derivations(), approvals=_Approvals())
        release = releases.create_from_derivation("ws_accept", "accept", {
            "derivation_id": "deriv_accept", "tool_id": "scanpy.qc", "version": "1.0.0",
            "name": "scanpy QC", "engine_ref": "nextflow:scanpy/qc@1.0.0",
            "image_digest": "sha256:" + "a" * 64,
            "container_image": "registry.example/scanpy@sha256:" + "a" * 64,
            "license": "MIT",
            "approval_id": "appr_freeze",
        })
        _check(checks, "tool_release_requires_approval", release.get("release_status") == "draft",
               "draft cannot production run")
        try:
            require_runnable_tool(release)
            _check(checks, "draft_rejected", False, "draft accepted")
        except Exception:
            _check(checks, "draft_rejected", True, "draft rejected by run admission")
        approved = releases.approve(
            "ws_accept", "human", "scanpy.qc", "1.0.0",
            approval_id="appr_accept",
        )
        try:
            require_runnable_tool(approved)
            _check(checks, "approved_runnable", approved.get("release_status") == "approved", "approved release runnable")
        except Exception as exc:  # noqa: BLE001
            _check(checks, "approved_runnable", False, str(exc))

    run = {"run_id": "run_accept", "metrics_json": '{"mapping_rate": 0.91}',
           "artifact_refs": [{"artifact_id": "artifact_accept", "sha256": "abc", "role": "output"}]}
    computed = build_computed_from_run(run, {"metric": "mapping_rate", "threshold": 0.70})
    try:
        tree = {"source_kind": "computed", "document_id": "artifact_accept", "node_id": "mapping_rate",
                "anchor": {"run_id": "run_accept", "artifact_id": "artifact_accept",
                           "metric": "mapping_rate", "value": 0.91}}
        EvidenceRef.from_tree(tree)
        _check(checks, "computed_evidence", computed.get("value") == 0.91, "metric -> EvidenceRef")
    except Exception as exc:  # noqa: BLE001
        _check(checks, "computed_evidence", False, str(exc))

    actual = {
        "metrics": {"mapping_rate": 0.91},
        "artifact_refs": [{"artifact_id": "artifact_accept", "sha256": "abc", "role": "output"}],
        "evidence_refs": [{"source_kind": "computed"}],
    }
    assertions = [
        {"kind": "metric_range", "path": "metrics.mapping_rate", "min": 0.70, "max": 1.0},
        {"kind": "artifact_sha256", "artifact_id": "artifact_accept", "expected": "abc"},
        {"kind": "artifact_role", "artifact_id": "artifact_accept", "expected": "output"},
        {"kind": "evidence_source", "path": "evidence_refs", "expected": "computed"},
    ]
    results = evaluate(assertions, actual)
    _check(checks, "bio_harness_assertions", all(item.passed for item in results),
           ",".join(item.name for item in results if not item.passed))
    _local_code_authoring_checks(checks)
    return {"ok": all(item["ok"] for item in checks), "checks": checks}


def pre_research_gate(plan_path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    phases = {phase.get("id"): phase for phase in data.get("phases", [])}
    b4 = phases.get("B4") or {}
    return {"ok": b4.get("status") == "pre_research", "status": b4.get("status"),
            "blocked_by": b4.get("blocked_by") or []}
