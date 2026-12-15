# sql_guard: allow-file
-- K1: ToolContract model and ToolRelease contract binding.

CREATE TABLE IF NOT EXISTS public.bio_tool_contracts (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    contract_id   text NOT NULL,
    tool_id       text NOT NULL,
    tool_version  text NOT NULL,
    contract_hash text NOT NULL,
    status        text NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','inspected','in_review','approved','deprecated','retired')),
    code_digest   text NOT NULL DEFAULT '',
    image_digest  text NOT NULL DEFAULT '',
    contract_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by    text NOT NULL DEFAULT '',
    approved_by   text NOT NULL DEFAULT '',
    approved_at   timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, contract_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bio_tool_contracts_hash
    ON public.bio_tool_contracts (workspace_id, contract_hash);

CREATE INDEX IF NOT EXISTS idx_bio_tool_contracts_tool
    ON public.bio_tool_contracts (workspace_id, tool_id, tool_version, status);

ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS contract_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS contract_hash text NOT NULL DEFAULT '';

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_tool_contracts TO scipal_core_app;
