# sql_guard: allow-file
-- S1.1: resumable run steps, checkpoints and run branch anchors.

CREATE TABLE IF NOT EXISTS public.bio_run_steps (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    run_id        text NOT NULL,
    step_id       text NOT NULL,
    node_id       text NOT NULL,
    sequence      integer NOT NULL DEFAULT 0,
    status        text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','running','awaiting_approval','completed','failed','skipped')),
    gate_policy   text NOT NULL DEFAULT 'none'
        CHECK (gate_policy IN ('none','checkpoint','review_after','approve_before')),
    gate_status   text NOT NULL DEFAULT 'not_required'
        CHECK (gate_status IN ('not_required','required','approved','rejected')),
    code_release_id text NOT NULL DEFAULT '',
    code_digest   text NOT NULL DEFAULT '',
    params_hash   text NOT NULL DEFAULT '',
    checkpoint_id text NOT NULL DEFAULT '',
    inputs_json   jsonb NOT NULL DEFAULT '{}'::jsonb,
    outputs_json  jsonb NOT NULL DEFAULT '{}'::jsonb,
    metrics_json  jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_code    text NOT NULL DEFAULT '',
    error_message text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    started_at    timestamptz,
    finished_at   timestamptz,
    updated_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, step_id),
    CONSTRAINT bio_run_steps_run_fk
        FOREIGN KEY (run_id) REFERENCES public.experiment_runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bio_run_steps_run
    ON public.bio_run_steps (workspace_id, run_id, sequence);

CREATE TABLE IF NOT EXISTS public.bio_run_checkpoints (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    checkpoint_id text NOT NULL,
    run_id        text NOT NULL,
    step_id       text NOT NULL DEFAULT '',
    node_id       text NOT NULL DEFAULT '',
    storage_site_id text NOT NULL DEFAULT '',
    storage_path  text NOT NULL DEFAULT '',
    state_digest  text NOT NULL DEFAULT '',
    artifact_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, checkpoint_id),
    CONSTRAINT bio_run_checkpoints_run_fk
        FOREIGN KEY (run_id) REFERENCES public.experiment_runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bio_run_checkpoints_run
    ON public.bio_run_checkpoints (workspace_id, run_id, created_at);

ALTER TABLE public.experiment_runs
    ADD COLUMN IF NOT EXISTS workflow_contract_hash text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS execution_mode text NOT NULL DEFAULT 'straight_through',
    ADD COLUMN IF NOT EXISTS base_step_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS base_checkpoint_id text NOT NULL DEFAULT '';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'experiment_runs_execution_mode_check'
    ) THEN
        ALTER TABLE public.experiment_runs
            ADD CONSTRAINT experiment_runs_execution_mode_check
            CHECK (execution_mode IN ('straight_through','stepwise','staged'));
    END IF;
END
$$;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_run_steps TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_run_checkpoints TO scipal_core_app;
