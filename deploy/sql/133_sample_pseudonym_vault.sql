# sql_guard: allow-file
-- P0.18: controlled real-ID <-> per-study pseudonym mapping vault.

CREATE SCHEMA IF NOT EXISTS security;

CREATE TABLE IF NOT EXISTS security.sample_pseudonym_vault (
    workspace_id text NOT NULL DEFAULT 'ws_default',
    study_id text NOT NULL,
    pseudonym_id text NOT NULL,
    sample_id text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, study_id, pseudonym_id),
    UNIQUE (workspace_id, study_id, sample_id)
);

REVOKE ALL ON security.sample_pseudonym_vault FROM PUBLIC;
GRANT USAGE ON SCHEMA security TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON security.sample_pseudonym_vault TO scipal_core_app;
