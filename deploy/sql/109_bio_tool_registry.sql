# sql_guard: allow-file
-- P0-5: versioned executable tool registry for bio runs.

CREATE TABLE IF NOT EXISTS public.experiment_tools (
    workspace_id     text NOT NULL DEFAULT 'ws_default',
    tool_id          text NOT NULL,
    version          text NOT NULL,
    name             text NOT NULL DEFAULT '',
    description      text NOT NULL DEFAULT '',
    engine_ref       text NOT NULL,
    image_digest     text NOT NULL,
    entrypoint       text NOT NULL DEFAULT '',
    input_schema     jsonb NOT NULL DEFAULT '{}'::jsonb,
    output_schema    jsonb NOT NULL DEFAULT '{}'::jsonb,
    parameter_schema jsonb NOT NULL DEFAULT '{}'::jsonb,
    qc_contract      jsonb NOT NULL DEFAULT '{}'::jsonb,
    resource_profile jsonb NOT NULL DEFAULT '{}'::jsonb,
    status           text NOT NULL DEFAULT 'active'
        CHECK (status IN ('draft','active','retired')),
    created_by       text NOT NULL DEFAULT '',
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, tool_id, version)
);

CREATE INDEX IF NOT EXISTS idx_experiment_tools_tool
    ON public.experiment_tools(workspace_id, tool_id, status);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.experiment_tools TO scipal_core_app;
GRANT SELECT ON public.experiment_tools TO scipal_core_reader;
