# sql_guard: allow-file
-- P1-2: durable bio run worker state and transactional run-event outbox.

ALTER TABLE public.experiment_runs
    ADD COLUMN IF NOT EXISTS tool_id text,
    ADD COLUMN IF NOT EXISTS tool_version text,
    ADD COLUMN IF NOT EXISTS engine_ref text,
    ADD COLUMN IF NOT EXISTS parameter_set_id text,
    ADD COLUMN IF NOT EXISTS data_class text NOT NULL DEFAULT 'raw',
    ADD COLUMN IF NOT EXISTS input_artifact_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS idempotency_key text,
    ADD COLUMN IF NOT EXISTS claimed_by text,
    ADD COLUMN IF NOT EXISTS lease_until timestamptz,
    ADD COLUMN IF NOT EXISTS attempts integer NOT NULL DEFAULT 0;

CREATE UNIQUE INDEX IF NOT EXISTS idx_experiment_runs_idempotency
    ON public.experiment_runs(workspace_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_experiment_runs_lease
    ON public.experiment_runs(status, lease_until);

CREATE TABLE IF NOT EXISTS public.experiment_run_events (
    id              bigserial PRIMARY KEY,
    run_id          text NOT NULL,
    kind            text NOT NULL,
    payload_json    jsonb NOT NULL DEFAULT '{}'::jsonb,
    idempotency_key text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    published_at    timestamptz,
    UNIQUE (run_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_experiment_run_events_pending
    ON public.experiment_run_events(published_at, id);
