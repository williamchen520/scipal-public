# sql_guard: allow-file
-- Recent audit-report queries filter by workspace and order by recency.

CREATE INDEX IF NOT EXISTS idx_experiment_runs_report_recent
    ON public.experiment_runs (workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_human_approvals_report_recent
    ON public.human_approvals (workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_parameter_memories_report_recent
    ON public.parameter_memories (workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_code_derivations_report_recent
    ON public.code_derivations (workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_experiment_tools_report_recent
    ON public.experiment_tools (workspace_id, updated_at DESC);
