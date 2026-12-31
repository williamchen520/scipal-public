"""PostgreSQL store for Harness H1."""
from __future__ import annotations

import json
import uuid
from typing import Any

from services.db.pg_pool import harness_connection
from services.db.tenant_pilot import set_search_path
from services.harness.contracts import AssertionResult, Snapshot, TraceEvent, TrialRun, TrialSpec

DEFAULT_TRACE_PAGE = 200
MAX_TRACE_PAGE = 1000


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _trial_from_row(row: Any) -> TrialSpec:
    return TrialSpec(
        trial_id=str(row["trial_id"]),
        name=str(row["name"]),
        fixture_ref=str(row["fixture_ref"] or ""),
        agent_ref=str(row["agent_ref"] or ""),
        assertions=tuple(row["assertions"] or ()),
        tool_policy=dict(row["tool_policy"] or {}),
        snapshot_policy=dict(row["snapshot_policy"] or {}),
    )


class HarnessStore:
    def create_trial(self, spec: TrialSpec) -> TrialSpec:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "INSERT INTO harness.trials "
                "(trial_id, name, fixture_ref, agent_ref, tool_policy, assertions, snapshot_policy) "
                "VALUES (%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb) "
                "ON CONFLICT (trial_id) DO NOTHING",
                (
                    spec.trial_id,
                    spec.name,
                    spec.fixture_ref,
                    spec.agent_ref,
                    _json(spec.tool_policy),
                    _json(list(spec.assertions)),
                    _json(spec.snapshot_policy),
                ),
            )
        return self.get_trial(spec.trial_id) or spec

    def get_trial(self, trial_id: str) -> TrialSpec | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            row = pg.execute(
                "SELECT trial_id,name,fixture_ref,agent_ref,assertions,tool_policy,snapshot_policy "
                "FROM harness.trials WHERE trial_id=%s",
                (trial_id,),
            ).fetchone()
        if not row:
            return None
        return _trial_from_row(row)

    def list_trials(self) -> list[TrialSpec]:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            rows = pg.execute(
                "SELECT trial_id,name,fixture_ref,agent_ref,assertions,tool_policy,snapshot_policy "
                "FROM harness.trials ORDER BY created_at, trial_id"
            ).fetchall()
        return [_trial_from_row(row) for row in rows]

    def create_snapshot(self, snapshot: Snapshot) -> Snapshot:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "INSERT INTO harness.snapshots "
                "(snapshot_id,dataset_hash,tool_versions,model_ref,prompt_hash,image_digest,seed) "
                "VALUES (%s,%s,%s::jsonb,%s,%s,%s,%s) ON CONFLICT (snapshot_id) DO NOTHING",
                (
                    snapshot.snapshot_id,
                    snapshot.dataset_hash,
                    _json(snapshot.tool_versions),
                    snapshot.model_ref,
                    snapshot.prompt_hash,
                    snapshot.image_digest,
                    snapshot.seed,
                ),
            )
        return self.get_snapshot(snapshot.snapshot_id) or snapshot

    def get_snapshot(self, snapshot_id: str) -> Snapshot | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            row = pg.execute(
                "SELECT snapshot_id,dataset_hash,tool_versions,model_ref,prompt_hash,image_digest,seed "
                "FROM harness.snapshots WHERE snapshot_id=%s",
                (snapshot_id,),
            ).fetchone()
        if not row:
            return None
        return Snapshot(
            snapshot_id=str(row["snapshot_id"]),
            dataset_hash=str(row["dataset_hash"] or ""),
            tool_versions=dict(row["tool_versions"] or {}),
            model_ref=str(row["model_ref"] or ""),
            prompt_hash=str(row["prompt_hash"] or ""),
            image_digest=str(row["image_digest"] or ""),
            seed=str(row["seed"] or ""),
        )

    def create_run(self, trial_id: str, *, snapshot_id: str = "", idempotency_key: str = "") -> TrialRun:
        if idempotency_key:
            existing = self.find_run(trial_id, idempotency_key)
            if existing:
                return existing
        run_id = f"hrun_{uuid.uuid4().hex[:16]}"
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "INSERT INTO harness.runs (run_id,trial_id,status,snapshot_id,idempotency_key) "
                "VALUES (%s,%s,'queued',%s,%s)",
                (run_id, trial_id, snapshot_id or None, idempotency_key),
            )
        return self.get_run(run_id) or TrialRun(run_id, trial_id, "queued", snapshot_id, idempotency_key)

    def find_run(self, trial_id: str, idempotency_key: str) -> TrialRun | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            row = pg.execute(
                "SELECT run_id FROM harness.runs WHERE trial_id=%s AND idempotency_key=%s",
                (trial_id, idempotency_key),
            ).fetchone()
        return self.get_run(str(row["run_id"])) if row else None

    def get_run(self, run_id: str) -> TrialRun | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            row = pg.execute(
                "SELECT run_id,trial_id,status,snapshot_id,idempotency_key,result,error "
                "FROM harness.runs WHERE run_id=%s",
                (run_id,),
            ).fetchone()
            if not row:
                return None
            assertions = pg.execute(
                "SELECT name,kind,passed,expected,actual,reason FROM harness.assertions "
                "WHERE run_id=%s ORDER BY created_at, assertion_id",
                (run_id,),
            ).fetchall()
        return TrialRun(
            run_id=str(row["run_id"]),
            trial_id=str(row["trial_id"]),
            status=str(row["status"]),
            snapshot_id=str(row["snapshot_id"] or ""),
            idempotency_key=str(row["idempotency_key"] or ""),
            result=dict(row["result"] or {}),
            error=str(row["error"] or ""),
            assertions=tuple(
                AssertionResult(
                    name=str(item["name"]),
                    kind=str(item["kind"]),
                    passed=bool(item["passed"]),
                    expected=item["expected"],
                    actual=item["actual"],
                    reason=str(item["reason"] or ""),
                )
                for item in assertions
            ),
        )

    def claim_queued(self, run_id: str = "") -> TrialRun | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            if run_id:
                row = pg.execute(
                    "UPDATE harness.runs SET status='running', started_at=now() "
                    "WHERE run_id=%s AND status='queued' RETURNING run_id",
                    (run_id,),
                ).fetchone()
            else:
                row = pg.execute(
                    "WITH next AS ("
                    "SELECT run_id FROM harness.runs WHERE status='queued' "
                    "ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1"
                    ") UPDATE harness.runs r SET status='running', started_at=now() "
                    "FROM next WHERE r.run_id=next.run_id RETURNING r.run_id"
                ).fetchone()
        return self.get_run(str(row["run_id"])) if row else None

    def mark_running(self, run_id: str) -> None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "UPDATE harness.runs SET status='running', started_at=now() WHERE run_id=%s AND status='queued'",
                (run_id,),
            )

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        error: str = "",
        assertions: tuple[AssertionResult, ...] = (),
    ) -> TrialRun:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "UPDATE harness.runs SET status=%s, result=%s::jsonb, error=%s, finished_at=now() WHERE run_id=%s",
                (status, _json(result or {}), error, run_id),
            )
            for assertion in assertions:
                assertion_id = f"asrt_{uuid.uuid4().hex[:16]}"
                pg.execute(
                    "INSERT INTO harness.assertions "
                    "(assertion_id,run_id,name,kind,passed,expected,actual,reason) "
                    "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)",
                    (
                        assertion_id,
                        run_id,
                        assertion.name,
                        assertion.kind,
                        assertion.passed,
                        _json(assertion.expected),
                        _json(assertion.actual),
                        assertion.reason,
                    ),
                )
        return self.get_run(run_id) or TrialRun(run_id, "", status)

    def cancel(self, run_id: str) -> TrialRun | None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "UPDATE harness.runs SET status='cancelled', finished_at=now() "
                "WHERE run_id=%s AND status IN ('queued','running')",
                (run_id,),
            )
        return self.get_run(run_id)

    def add_trace(self, run_id: str, event: TraceEvent) -> None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "INSERT INTO harness.trace_events (event_id,run_id,seq,kind,payload) "
                "VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT (run_id,seq) DO NOTHING",
                (f"tev_{uuid.uuid4().hex[:16]}", run_id, event.seq, event.kind, _json(event.payload)),
            )

    def list_trace(
        self,
        run_id: str,
        *,
        after_seq: int = 0,
        limit: int = DEFAULT_TRACE_PAGE,
    ) -> list[dict[str, Any]]:
        after = max(0, int(after_seq or 0))
        page = max(1, min(int(limit or DEFAULT_TRACE_PAGE), MAX_TRACE_PAGE))
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            rows = pg.execute(
                "SELECT seq,kind,payload,created_at FROM harness.trace_events "
                "WHERE run_id=%s AND seq > %s ORDER BY seq LIMIT %s",
                (run_id, after, page),
            ).fetchall()
        return [dict(row) for row in rows]
