# sql_guard: allow-file
-- T2.2: derived context snapshots for TS Agent re-handoff after compaction.
-- Snapshots are bounded and TTL-bound; they never replace authority tables.

CREATE TABLE IF NOT EXISTS public.ts_agent_context_snapshots (
    snapshot_id text PRIMARY KEY,
    workspace_id text NOT NULL,
    case_id text NOT NULL,
    task_id text NOT NULL DEFAULT '',
    run_id text NOT NULL DEFAULT '',
    context_id text NOT NULL,
    context_digest text NOT NULL,
    stage text NOT NULL,
    policy_version text NOT NULL,
    data_class text NOT NULL,
    snapshot_json jsonb NOT NULL,
    anchor_json jsonb NOT NULL,
    created_by text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    UNIQUE (workspace_id, context_id, context_digest)
);

CREATE INDEX IF NOT EXISTS ts_agent_context_snapshots_expiry_idx
    ON public.ts_agent_context_snapshots (workspace_id, expires_at);

GRANT SELECT, INSERT, DELETE ON public.ts_agent_context_snapshots TO scipal_core_app;
GRANT SELECT ON public.ts_agent_context_snapshots TO scipal_core_reader;
