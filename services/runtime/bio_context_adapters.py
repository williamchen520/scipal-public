"""Adapters that assemble BioContextPack from existing BioAgent services."""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import ContextPackError, build_context_pack
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.tool_inspection_memory import ToolInspectionMemoryStore


def _node(
    node_id: str, layer: str, node_type: str, label: str,
    **attributes: Any,
) -> dict[str, Any]:
    return {
        "node_id": node_id,
        "layer": layer,
        "type": node_type,
        "label": label,
        "attributes": attributes,
    }


def context_nodes(
    *,
    case: dict[str, Any],
    task_graphs: list[dict[str, Any]],
    runs: list[dict[str, Any]],
    episodes: list[dict[str, Any]],
    skills: list[dict[str, Any]],
    evidence_refs: list[str],
    audit_events: list[dict[str, Any]],
    tool_release: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    case_id = str(case.get("case_id") or "")
    case_node = f"case:{case_id}"
    nodes.append(_node(
        case_node, "semantic", "case_context",
        str(case.get("title") or case_id),
        objective=str(case.get("objective") or ""),
        assay=str(case.get("assay") or ""),
        organism=str(case.get("organism") or ""),
        data_class=str(case.get("data_class") or ""),
        mode=str(case.get("mode") or ""),
    ))
    for item in task_graphs:
        graph_id = str(item.get("task_graph_id") or "")
        if not graph_id:
            continue
        node_id = f"task_graph:{graph_id}"
        nodes.append(_node(
            node_id, "episodic", "task_graph", graph_id,
            version=item.get("version"),
            status=str(item.get("status") or ""),
            plan_hash=str(item.get("plan_hash") or ""),
        ))
        edges.append({"src": case_node, "dst": node_id, "relation": "step_link"})
    for item in runs:
        run_id = str(item.get("run_id") or "")
        if not run_id:
            continue
        node_id = f"run:{run_id}"
        nodes.append(_node(
            node_id, "episodic", "run", run_id,
            status=str(item.get("status") or ""),
            tool_id=str(item.get("tool_id") or ""),
            tool_version=str(item.get("tool_version") or ""),
        ))
        edges.append({"src": case_node, "dst": node_id, "relation": "step_link"})
    for item in episodes:
        episode_id = str(item.get("episode_id") or "")
        if not episode_id:
            continue
        node_id = f"episode:{episode_id}"
        nodes.append(_node(
            node_id, "episodic", "inspection_episode", episode_id,
            tool_id=str(item.get("tool_id") or ""),
            tool_version=str(item.get("tool_version") or ""),
            status=str(item.get("status") or ""),
            code_digest=str(item.get("code_digest") or ""),
        ))
        edges.append({"src": case_node, "dst": node_id, "relation": "step_link"})
    for item in skills:
        skill_id = str(item.get("skill_id") or "")
        if not skill_id:
            continue
        node_id = f"skill:{skill_id}"
        nodes.append(_node(
            node_id, "procedural", "candidate_skill", skill_id,
            tool_id=str(item.get("tool_id") or ""),
            tool_version=str(item.get("tool_version") or ""),
            status=str(item.get("status") or "candidate"),
        ))
    if tool_release:
        tool_id = str(tool_release.get("tool_id") or "")
        version = str(tool_release.get("version") or "")
        node_id = f"tool:{tool_id}@{version}"
        nodes.append(_node(
            node_id, "semantic", "tool_release", f"{tool_id}@{version}",
            tool_id=tool_id, version=version,
            status=str(tool_release.get("status") or ""),
            release_status=str(tool_release.get("release_status") or ""),
            license=str(tool_release.get("license") or ""),
        ))
    for ref in evidence_refs:
        text = str(ref)
        node_id = f"evidence:{text}"
        nodes.append(_node(
            node_id, "semantic", "evidence_ref", text, ref=text,
        ))
        edges.append({"src": node_id, "dst": case_node, "relation": "ground"})
    for event in audit_events:
        event_id = str(event.get("event_id") or "")
        if not event_id:
            continue
        node_id = f"audit:{event_id}"
        nodes.append(_node(
            node_id, "episodic", "audit_event", event_id,
            action=str(event.get("action") or ""),
            result=str(event.get("result") or ""),
            actor=str(event.get("actor_id") or ""),
            created_at=str(event.get("created_at") or ""),
        ))
    return nodes, edges


class BioContextAssembler:
    """Read existing records and build a bounded BioContextPack.

    Only IDs, statuses, versions and summaries are projected. Raw rows, source
    payloads and case context_json are deliberately excluded.
    """

    def __init__(
        self,
        *,
        cases: BioCaseRegistry | None = None,
        inspections: ToolInspectionMemoryStore | None = None,
    ) -> None:
        self.cases = cases or BioCaseRegistry()
        self.inspections = inspections or ToolInspectionMemoryStore()

    def build(
        self,
        *,
        workspace_id: str,
        case_id: str,
        stage: str,
        task_id: str = "",
        run_id: str = "",
        tool_id: str = "",
        policy_version: str = "bio-context-v0.1",
        token_budget: int = 4000,
        consumer: str = "unknown",
        tool_release: dict[str, Any] | None = None,
        evidence_refs: list[str] | None = None,
        audit_events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        case = self.cases.get_case(workspace_id, case_id)
        if not case:
            raise ContextPackError("case not found")
        task_graphs = self.cases.list_task_graphs(workspace_id, case_id)
        runs = self.cases.list_runs(workspace_id, case_id)
        episodes = self.inspections.list_episodes(workspace_id, tool_id=tool_id)
        skills = self.inspections.list_skills(workspace_id, tool_id=tool_id)
        nodes, edges = context_nodes(
            case=case,
            task_graphs=task_graphs,
            runs=runs,
            episodes=episodes,
            skills=skills,
            evidence_refs=list(evidence_refs or []),
            audit_events=list(audit_events or []),
            tool_release=tool_release,
        )
        return build_context_pack(
            workspace_id=workspace_id,
            case_id=case_id,
            task_id=task_id,
            run_id=run_id,
            stage=stage,
            policy_version=policy_version,
            data_class=str(case.get("data_class") or "unknown"),
            token_budget=token_budget,
            consumer=consumer,
            nodes=nodes,
            edges=edges,
            evidence_refs=list(evidence_refs or []),
            versions={
                "case": str(case.get("updated_at") or case_id),
                "task_graphs": str(len(task_graphs)),
                "runs": str(len(runs)),
                "tool": str((tool_release or {}).get("tool_id") or ""),
            },
            freshness={"case_updated_at": str(case.get("updated_at") or "")},
        )
