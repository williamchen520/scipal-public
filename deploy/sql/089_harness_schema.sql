-- # sql_guard: allow-file
-- H1: independent Harness control plane. No MCP, no execution adapter.
BEGIN;

CREATE SCHEMA IF NOT EXISTS harness;

CREATE TABLE IF NOT EXISTS harness.trials (
    trial_id       text PRIMARY KEY,
    name           text NOT NULL,
    fixture_ref    text NOT NULL DEFAULT '',
    agent_ref      text NOT NULL DEFAULT '',
    tool_policy    jsonb NOT NULL DEFAULT '{}'::jsonb,
    assertions     jsonb NOT NULL DEFAULT '[]'::jsonb,
    snapshot_policy jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS harness.snapshots (
    snapshot_id    text PRIMARY KEY,
    dataset_hash   text NOT NULL DEFAULT '',
    tool_versions  jsonb NOT NULL DEFAULT '{}'::jsonb,
    model_ref      text NOT NULL DEFAULT '',
    prompt_hash    text NOT NULL DEFAULT '',
    image_digest   text NOT NULL DEFAULT '',
    seed           text NOT NULL DEFAULT '',
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS harness.runs (
    run_id          text PRIMARY KEY,
    trial_id        text NOT NULL REFERENCES harness.trials(trial_id) ON DELETE CASCADE,
    status          text NOT NULL DEFAULT 'queued',
    snapshot_id     text REFERENCES harness.snapshots(snapshot_id),
    idempotency_key text NOT NULL DEFAULT '',
    result          jsonb NOT NULL DEFAULT '{}'::jsonb,
    error           text NOT NULL DEFAULT '',
    created_at      timestamptz NOT NULL DEFAULT now(),
    started_at      timestamptz,
    finished_at     timestamptz,
    CONSTRAINT harness_runs_status_check CHECK (
        status IN ('queued','running','completed','failed','cancelled')
    )
);

CREATE TABLE IF NOT EXISTS harness.assertions (
    assertion_id   text PRIMARY KEY,
    run_id         text NOT NULL REFERENCES harness.runs(run_id) ON DELETE CASCADE,
    name           text NOT NULL,
    kind           text NOT NULL,
    passed         boolean NOT NULL,
    expected       jsonb NOT NULL DEFAULT '{}'::jsonb,
    actual         jsonb NOT NULL DEFAULT '{}'::jsonb,
    reason         text NOT NULL DEFAULT '',
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS harness.trace_events (
    event_id       text PRIMARY KEY,
    run_id         text NOT NULL REFERENCES harness.runs(run_id) ON DELETE CASCADE,
    seq            integer NOT NULL,
    kind           text NOT NULL,
    payload        jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, seq)
);

CREATE INDEX IF NOT EXISTS idx_harness_runs_trial ON harness.runs(trial_id, created_at);
CREATE INDEX IF NOT EXISTS idx_harness_assertions_run ON harness.assertions(run_id);
CREATE INDEX IF NOT EXISTS idx_harness_trace_run ON harness.trace_events(run_id, seq);
CREATE UNIQUE INDEX IF NOT EXISTS uq_harness_runs_idempotency
    ON harness.runs(trial_id, idempotency_key)
    WHERE idempotency_key <> '';

GRANT USAGE ON SCHEMA harness TO scipal_core_app, scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA harness TO scipal_core_app;
GRANT SELECT ON ALL TABLES IN SCHEMA harness TO scipal_core_reader;

COMMIT;
