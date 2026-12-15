# sql_guard: allow-file
-- B6: DSH code workspaces and candidate code derivations.

CREATE TABLE IF NOT EXISTS public.code_workspaces (
    workspace_id         text NOT NULL DEFAULT 'ws_default',
    code_workspace_id    text NOT NULL,
    base_snapshot_id     text NOT NULL,
    base_tool_release    text NOT NULL DEFAULT '',
    workspace_path       text NOT NULL,
    status               text NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','sealed','rejected')),
    created_by           text NOT NULL DEFAULT '',
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, code_workspace_id)
);

CREATE TABLE IF NOT EXISTS public.code_derivations (
    workspace_id         text NOT NULL DEFAULT 'ws_default',
    derivation_id        text NOT NULL,
    code_workspace_id    text NOT NULL,
    base_snapshot_id     text NOT NULL,
    base_tool_release    text NOT NULL DEFAULT '',
    patch_hash           text NOT NULL,
    patch_text           text NOT NULL,
    tests_json           jsonb NOT NULL DEFAULT '[]'::jsonb,
    test_status          text NOT NULL DEFAULT 'not_run'
        CHECK (test_status IN ('passed','failed','not_run')),
    sbom_json            jsonb NOT NULL DEFAULT '{}'::jsonb,
    notes                text NOT NULL DEFAULT '',
    status               text NOT NULL DEFAULT 'candidate'
        CHECK (status IN ('candidate','approved','rejected')),
    created_by           text NOT NULL DEFAULT '',
    created_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, derivation_id),
    CONSTRAINT code_derivations_workspace_fk
        FOREIGN KEY (workspace_id, code_workspace_id)
        REFERENCES public.code_workspaces (workspace_id, code_workspace_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_code_derivations_workspace
    ON public.code_derivations(workspace_id, code_workspace_id, created_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.code_workspaces TO scipal_core_app;
GRANT SELECT ON public.code_workspaces TO scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.code_derivations TO scipal_core_app;
GRANT SELECT ON public.code_derivations TO scipal_core_reader;
