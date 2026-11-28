-- # sql_guard: allow-file
-- Phase B: independent arbitration state.
-- Historical claims.claim_card_events ticket:* rows are projected by
-- scripts/backfill_arbitration_tickets.py; they are not deleted.
BEGIN;

CREATE SCHEMA IF NOT EXISTS arbitration;

CREATE TABLE IF NOT EXISTS arbitration.cases (
    case_id      text PRIMARY KEY,
    subject_type text NOT NULL,
    subject_id   text NOT NULL,
    workspace_id text NOT NULL DEFAULT '',
    policy_id    text NOT NULL DEFAULT 'default',
    state        text NOT NULL DEFAULT 'pending',
    opened_by    text NOT NULL DEFAULT '',
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT arbitration_cases_state_check CHECK (
        state IN ('none','pending','reviewing','accepted_main','accepted_side','rejected_rerun','disputed')
    )
);

CREATE TABLE IF NOT EXISTS arbitration.positions (
    position_id  text PRIMARY KEY,
    case_id      text NOT NULL REFERENCES arbitration.cases(case_id) ON DELETE CASCADE,
    agent_id     text NOT NULL,
    agent_version text NOT NULL DEFAULT '',
    stance       text NOT NULL,
    evidence_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    rationale    text NOT NULL DEFAULT '',
    confidence   numeric,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT arbitration_positions_stance_check CHECK (stance IN ('supports','opposes','neutral'))
);

CREATE TABLE IF NOT EXISTS arbitration.events (
    event_id      text PRIMARY KEY,
    case_id       text NOT NULL REFERENCES arbitration.cases(case_id) ON DELETE CASCADE,
    action        text NOT NULL,
    actor         text NOT NULL DEFAULT '',
    payload_json  jsonb NOT NULL DEFAULT '{}'::jsonb,
    legacy_source text,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_arbitration_cases_subject
    ON arbitration.cases(subject_type, subject_id);
CREATE INDEX IF NOT EXISTS idx_arbitration_events_case
    ON arbitration.events(case_id, created_at);
CREATE INDEX IF NOT EXISTS idx_arbitration_positions_case
    ON arbitration.positions(case_id);

GRANT USAGE ON SCHEMA arbitration TO scipal_core_app, scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA arbitration TO scipal_core_app;
GRANT SELECT ON ALL TABLES IN SCHEMA arbitration TO scipal_core_reader;

COMMIT;
