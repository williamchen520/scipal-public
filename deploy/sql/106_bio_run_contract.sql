# sql_guard: allow-file
-- P0-1: bio run contract, additive columns on experiment_runs.

ALTER TABLE public.experiment_runs
    ADD COLUMN IF NOT EXISTS parent_run_id text,
    ADD COLUMN IF NOT EXISTS phase text NOT NULL DEFAULT 'execution',
    ADD COLUMN IF NOT EXISTS runner_kind text,
    ADD COLUMN IF NOT EXISTS runner_job_id text,
    ADD COLUMN IF NOT EXISTS code_version text,
    ADD COLUMN IF NOT EXISTS image_digest text,
    ADD COLUMN IF NOT EXISTS parameter_version text,
    ADD COLUMN IF NOT EXISTS metrics_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS artifact_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS error_code text,
    ADD COLUMN IF NOT EXISTS error_message text,
    ADD COLUMN IF NOT EXISTS correlation_id text;

CREATE INDEX IF NOT EXISTS idx_experiment_runs_runner_job_id
    ON public.experiment_runs (runner_job_id);
CREATE INDEX IF NOT EXISTS idx_experiment_runs_workspace_status
    ON public.experiment_runs (workspace_id, status);
