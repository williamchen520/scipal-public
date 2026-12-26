"""B8: BioCase, TaskGraph/plan hash, report, review, observation and decision trace."""
from __future__ import annotations
from services.security.enforcement import require_service_authorization

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


from services.runtime.bio_modes import policy_for, validate_mode


class BioCaseError(ValueError):
    def __init__(self, message: str, code: str = "bio_case_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def plan_hash(graph: dict[str, Any]) -> str:
    body = {key: value for key, value in graph.items() if key != "plan_hash"}
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def validate_graph(graph: Any) -> dict[str, Any]:
    if not isinstance(graph, dict):
        raise BioCaseError("graph must be an object", "invalid_graph")
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise BioCaseError("nodes and edges must be lists", "invalid_graph")
    ids = set()
    for node in nodes:
        if not isinstance(node, dict) or not str(node.get("node_id") or "").strip():
            raise BioCaseError("each task graph node needs node_id", "invalid_graph")
        node_id = str(node["node_id"])
        if node_id in ids:
            raise BioCaseError("duplicate node_id", "invalid_graph")
        ids.add(node_id)
    for edge in edges:
        if not isinstance(edge, dict):
            raise BioCaseError("edge must be an object", "invalid_graph")
        if str(edge.get("from") or "") not in ids or str(edge.get("to") or "") not in ids:
            raise BioCaseError("edge references an unknown node", "invalid_graph")
    return {"nodes": nodes, "edges": edges}


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "updated_at", "approved_at", "observed_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    for key in ("context_json", "graph_json", "sections_json", "run_ids", "artifact_refs", "evidence_refs",
                "risks", "input_refs", "output_refs", "counts_json", "progress_json", "task_attempts_json"):
        if key in value:
            target = key[:-5] if key.endswith("_json") else key
            value[target] = value.pop(key) or ({} if target in {"context", "graph", "sections", "counts", "progress"} else [])
    return value


class BioCaseRegistry:
    def create_case(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        if not str(workspace_id or "").strip():
            raise BioCaseError("workspace_id is required", "invalid_request")
        case_id = str(payload.get("case_id") or ("case_" + uuid.uuid4().hex[:16]))
        data_class = str(payload.get("data_class") or "raw")
        if data_class not in {"raw", "mixed", "public"}:
            raise BioCaseError("invalid data_class", "invalid_request")
        mode = "research"
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_cases (workspace_id,case_id,title,objective,assay,organism,data_class,mode,context_json,status,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s) "
                "ON CONFLICT (workspace_id,case_id) DO UPDATE SET title=EXCLUDED.title, objective=EXCLUDED.objective, "
                "assay=EXCLUDED.assay, organism=EXCLUDED.organism, data_class=EXCLUDED.data_class, "
                "context_json=EXCLUDED.context_json, updated_at=now() RETURNING *",
                (workspace_id, case_id, str(payload.get("title") or ""), str(payload.get("objective") or ""),
                 str(payload.get("assay") or ""), str(payload.get("organism") or ""), data_class, mode,
                 json.dumps(payload.get("context") or {}, ensure_ascii=False), "draft", actor),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def get_case_mode(self, workspace_id: str, case_id: str) -> dict[str, Any]:
        case = self.get_case(workspace_id, case_id)
        if case is None:
            raise BioCaseError("case not found", "case_not_found")
        return {"case_id": case_id, **policy_for(case.get("mode") or "research")}

    def set_case_mode(self, workspace_id: str, actor: str, case_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        case = self.get_case(workspace_id, case_id)
        if case is None:
            raise BioCaseError("case not found", "case_not_found")
        try:
            mode = validate_mode(payload.get("mode"))
        except ValueError as exc:
            raise BioCaseError("invalid mode", "invalid_request") from exc
        previous = case.get("mode") or "research"
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_cases SET mode=%s, updated_at=now() WHERE workspace_id=%s AND case_id=%s RETURNING *",
                (mode, workspace_id, case_id),
            ).fetchone()
            pg.commit()
        trace = self.add_decision_trace(workspace_id, actor, {
            "case_id": case_id,
            "actor": actor,
            "decision_type": "mode_changed",
            "subject_id": case_id,
            "input_refs": [{"mode": previous}],
            "output_refs": [{"mode": mode}],
            "rationale": str(payload.get("rationale") or ""),
        })
        result = _row(row) or {}
        result["policy"] = policy_for(mode)
        result["decision_trace"] = trace
        return result

    def get_case(self, workspace_id: str, case_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute("SELECT * FROM bio_cases WHERE workspace_id=%s AND case_id=%s", (workspace_id, case_id)).fetchone()
        return _row(row)

    def list_cases(self, workspace_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute("SELECT * FROM bio_cases WHERE workspace_id=%s ORDER BY created_at DESC", (workspace_id,)).fetchall()
        return [_row(row) for row in rows if row]

    def create_task_graph(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        case_id = str(payload.get("case_id") or "").strip()
        if not case_id or self.get_case(workspace_id, case_id) is None:
            raise BioCaseError("case not found", "case_not_found")
        graph = validate_graph(payload.get("graph") or {"nodes": [], "edges": []})
        task_graph_id = str(payload.get("task_graph_id") or ("tg_" + uuid.uuid4().hex[:16]))
        digest = plan_hash(graph)
        with core_connection() as pg:
            set_search_path(pg, "public")
            version_row = pg.execute(
                "SELECT COALESCE(MAX(version),0)+1 AS next_version FROM bio_task_graphs "
                "WHERE workspace_id=%s AND case_id=%s",
                (workspace_id, case_id),
            ).fetchone()
            version = int(version_row["next_version"] if isinstance(version_row, dict) else version_row[0])
            row = pg.execute(
                "INSERT INTO bio_task_graphs (workspace_id,task_graph_id,case_id,version,plan_hash,status,graph_json,created_by) "
                "VALUES (%s,%s,%s,%s,%s,'awaiting_review',%s::jsonb,%s) "
                "ON CONFLICT (workspace_id,task_graph_id) DO NOTHING RETURNING *",
                (workspace_id, task_graph_id, case_id, version, digest,
                 json.dumps({**graph, "plan_hash": digest}, ensure_ascii=False), actor),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def get_task_graph(self, workspace_id: str, task_graph_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_task_graphs WHERE workspace_id=%s AND task_graph_id=%s",
                (workspace_id, task_graph_id),
            ).fetchone()
        return _row(row)

    def approve_task_graph(self, workspace_id: str, actor: str, task_graph_id: str) -> dict[str, Any]:
        require_service_authorization("write")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_task_graphs SET status='approved', approved_by=%s, approved_at=now() "
                "WHERE workspace_id=%s AND task_graph_id=%s AND status='awaiting_review' RETURNING *",
                (actor, workspace_id, task_graph_id),
            ).fetchone()
            pg.commit()
        if row is None:
            raise BioCaseError("task graph not found or not awaiting review", "task_graph_not_approvable")
        return _row(row) or {}

    def create_report(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        case_id = str(payload.get("case_id") or "").strip()
        if not case_id or self.get_case(workspace_id, case_id) is None:
            raise BioCaseError("case not found", "case_not_found")
        report_id = str(payload.get("report_id") or ("report_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            revision_row = pg.execute(
                "SELECT COALESCE(MAX(revision),0)+1 AS next_revision FROM bio_reports "
                "WHERE workspace_id=%s AND case_id=%s",
                (workspace_id, case_id),
            ).fetchone()
            revision = int(revision_row["next_revision"] if isinstance(revision_row, dict) else revision_row[0])
            row = pg.execute(
                "INSERT INTO bio_reports (workspace_id,report_id,case_id,revision,status,sections_json,run_ids,artifact_refs,evidence_refs,created_by) "
                "VALUES (%s,%s,%s,%s,'draft',%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s) "
                "ON CONFLICT (workspace_id,report_id) DO NOTHING RETURNING *",
                (workspace_id, report_id, case_id, revision,
                 json.dumps(payload.get("sections") or {}, ensure_ascii=False),
                 json.dumps(payload.get("run_ids") or [], ensure_ascii=False),
                 json.dumps(payload.get("artifact_refs") or [], ensure_ascii=False),
                 json.dumps(payload.get("evidence_refs") or [], ensure_ascii=False), actor),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def list_task_graphs(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_task_graphs WHERE workspace_id=%s AND case_id=%s ORDER BY version DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_runs(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM experiment_runs WHERE workspace_id=%s AND case_id=%s ORDER BY created_at DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_reports(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_reports WHERE workspace_id=%s AND case_id=%s ORDER BY revision DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def get_report(self, workspace_id: str, report_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_reports WHERE workspace_id=%s AND report_id=%s",
                (workspace_id, report_id),
            ).fetchone()
        return _row(row)

    def review_report(self, workspace_id: str, actor: str, report_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        report = self.get_report(workspace_id, report_id)
        if report is None:
            raise BioCaseError("report not found", "report_not_found")
        if report.get("status") == "signed":
            raise BioCaseError("signed report is immutable", "report_signed")
        verdict = str(payload.get("verdict") or "needs_work")
        review_payload = {
            "subject_type": "report",
            "subject_id": report_id,
            "verdict": verdict,
            "risks": payload.get("risks") or [],
            "next_action": str(payload.get("next_action") or ""),
        }
        review = self.add_review(workspace_id, actor, review_payload)
        if verdict == "supported":
            with core_connection() as pg:
                set_search_path(pg, "public")
                pg.execute(
                    "UPDATE bio_reports SET status='reviewed' WHERE workspace_id=%s AND report_id=%s AND status='draft'",
                    (workspace_id, report_id),
                )
                pg.commit()
        return {"report": self.get_report(workspace_id, report_id), "review": review}

    def signoff_report(self, workspace_id: str, actor: str, report_id: str) -> dict[str, Any]:
        require_service_authorization("write")
        report = self.get_report(workspace_id, report_id)
        if report is None:
            raise BioCaseError("report not found", "report_not_found")
        if report.get("status") != "reviewed":
            raise BioCaseError("report must be reviewed before signoff", "report_not_reviewed")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_reports SET status='signed', human_signoff=%s "
                "WHERE workspace_id=%s AND report_id=%s AND status='reviewed' RETURNING *",
                (actor, workspace_id, report_id),
            ).fetchone()
            pg.commit()
        if row is None:
            raise BioCaseError("report could not be signed", "report_signoff_failed")
        return _row(row) or {}

    def list_reviews(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_review_records WHERE workspace_id=%s AND ("
                "(subject_type='case' AND subject_id=%s) OR subject_id IN ("
                "SELECT task_graph_id FROM bio_task_graphs WHERE workspace_id=%s AND case_id=%s) OR subject_id IN ("
                "SELECT report_id FROM bio_reports WHERE workspace_id=%s AND case_id=%s) OR subject_id IN ("
                "SELECT run_id FROM experiment_runs WHERE workspace_id=%s AND case_id=%s)) ORDER BY created_at DESC",
                (workspace_id, case_id, workspace_id, case_id, workspace_id, case_id, workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_reviews_by_subject(self, workspace_id: str, subject_type: str, subject_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_review_records WHERE workspace_id=%s AND subject_type=%s AND subject_id=%s ORDER BY created_at DESC",
                (workspace_id, subject_type, subject_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_decision_traces(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_decision_traces WHERE workspace_id=%s AND case_id=%s ORDER BY created_at DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def list_observations(self, workspace_id: str, run_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_execution_observations WHERE workspace_id=%s AND run_id=%s ORDER BY sequence",
                (workspace_id, run_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def add_review(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        subject_type = str(payload.get("subject_type") or "")
        verdict = str(payload.get("verdict") or "")
        if not subject_type or not str(payload.get("subject_id") or "").strip():
            raise BioCaseError("subject_type and subject_id are required", "invalid_request")
        if verdict not in {"supported", "refuted", "needs_work", "inconclusive"}:
            raise BioCaseError("invalid verdict", "invalid_request")
        review_id = str(payload.get("review_id") or ("review_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_review_records (workspace_id,review_id,subject_type,subject_id,reviewer_type,verdict,evidence_refs,risks,next_action,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s) "
                "ON CONFLICT (workspace_id,review_id) DO NOTHING RETURNING *",
                (workspace_id, review_id, subject_type, str(payload.get("subject_id")), "human",
                 verdict, json.dumps(payload.get("evidence_refs") or [], ensure_ascii=False),
                 json.dumps(payload.get("risks") or [], ensure_ascii=False),
                 str(payload.get("next_action") or ""), actor),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def add_decision_trace(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        case_id = str(payload.get("case_id") or "").strip()
        if not case_id or self.get_case(workspace_id, case_id) is None:
            raise BioCaseError("case not found", "case_not_found")
        trace_id = str(payload.get("trace_id") or ("trace_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_decision_traces (workspace_id,trace_id,case_id,actor,decision_type,subject_id,input_refs,output_refs,rationale,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s) "
                "ON CONFLICT (workspace_id,trace_id) DO NOTHING RETURNING *",
                (workspace_id, trace_id, case_id, actor, str(payload.get("decision_type") or ""),
                 str(payload.get("subject_id") or ""),
                 json.dumps(payload.get("input_refs") or [], ensure_ascii=False),
                 json.dumps(payload.get("output_refs") or [], ensure_ascii=False),
                 str(payload.get("rationale") or ""), actor),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def add_observation(self, workspace_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        run_id = str(payload.get("run_id") or "").strip()
        if not run_id:
            raise BioCaseError("run_id is required", "invalid_request")
        observation_id = str(payload.get("observation_id") or ("obs_" + uuid.uuid4().hex[:16]))
        sequence = int(payload.get("sequence") or 0)
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_execution_observations (workspace_id,observation_id,run_id,site_id,sequence,state,counts_json,progress_json,task_attempts_json) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb) "
                "ON CONFLICT (workspace_id,run_id,sequence) DO NOTHING RETURNING *",
                (workspace_id, observation_id, run_id, str(payload.get("site_id") or ""), sequence,
                 str(payload.get("state") or "running"),
                 json.dumps(payload.get("counts") or {}, ensure_ascii=False),
                 json.dumps(payload.get("progress") or {}, ensure_ascii=False),
                 json.dumps(payload.get("task_attempts") or [], ensure_ascii=False)),
            ).fetchone()
            if row is not None:
                pg.commit()
        return _row(row) or {}
