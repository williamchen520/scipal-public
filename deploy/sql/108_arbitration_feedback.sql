# sql_guard: allow-file
-- P0-4: durable parameter feedback for arbitration cases.

CREATE TABLE IF NOT EXISTS arbitration.feedbacks (
    feedback_id     text PRIMARY KEY,
    case_id         text NOT NULL REFERENCES arbitration.cases(case_id) ON DELETE CASCADE,
    target_agent_id text NOT NULL,
    target_step     text NOT NULL DEFAULT '',
    parameter       text NOT NULL,
    current_value   jsonb,
    suggested_value jsonb,
    bounds          jsonb,
    reason          text NOT NULL DEFAULT '',
    evidence_refs   jsonb NOT NULL DEFAULT '[]'::jsonb,
    confidence      numeric,
    requires_human  boolean NOT NULL DEFAULT true,
    status          text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','applied','rejected','superseded')),
    created_by      text NOT NULL DEFAULT '',
    created_at      timestamptz NOT NULL DEFAULT now(),
    applied_at      timestamptz
);

CREATE INDEX IF NOT EXISTS idx_arbitration_feedback_case
    ON arbitration.feedbacks(case_id, status, created_at);

GRANT USAGE ON SCHEMA arbitration TO scipal_core_app, scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON arbitration.feedbacks TO scipal_core_app;
GRANT SELECT ON arbitration.feedbacks TO scipal_core_reader;
