# sql_guard: allow-file
-- H5 main-chain: persisted materialization, sandbox validation and Harness evidence.

CREATE TABLE IF NOT EXISTS public.code_materializations (
    workspace_id              text NOT NULL DEFAULT 'ws_default',
    materialization_id        text NOT NULL,
    code_workspace_id         text NOT NULL,
    derivation_id             text NOT NULL,
    base_snapshot_id          text NOT NULL DEFAULT '',
    patch_hash                text NOT NULL,
    bundle_id                 text NOT NULL DEFAULT '',
    bundle_hash               text NOT NULL,
    workspace_path            text NOT NULL,
    bundle_path               text NOT NULL DEFAULT '',
    source_root               text NOT NULL DEFAULT '',
    bundle_json               jsonb NOT NULL DEFAULT '{}'::jsonb,
    status                    text NOT NULL DEFAULT 'materialized'
        CHECK (status IN ('materialized','validated','validation_failed','rejected')),
    validation_json           jsonb NOT NULL DEFAULT '{}'::jsonb,
    validation_status         text NOT NULL DEFAULT 'not_run'
        CHECK (validation_status IN ('passed','failed','not_run')),
    validation_failure_code   text NOT NULL DEFAULT '',
    validation_digest         text NOT NULL DEFAULT '',
    harness_json              jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by                text NOT NULL DEFAULT '',
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, materialization_id),
    CONSTRAINT code_materializations_workspace_fk
        FOREIGN KEY (workspace_id, code_workspace_id)
        REFERENCES public.code_workspaces (workspace_id, code_workspace_id)
        ON DELETE RESTRICT,
    CONSTRAINT code_materializations_derivation_fk
        FOREIGN KEY (workspace_id, derivation_id)
        REFERENCES public.code_derivations (workspace_id, derivation_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_code_materializations_derivation
    ON public.code_materializations(workspace_id, derivation_id, created_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.code_materializations TO scipal_core_app;
GRANT SELECT ON public.code_materializations TO scipal_core_reader;
