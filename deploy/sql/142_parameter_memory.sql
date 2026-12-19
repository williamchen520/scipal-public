-- # sql_guard: allow-file (open-source report P2 parameter-level memory)
-- Store tool parameter outcomes for evidence-based reuse.

CREATE TABLE IF NOT EXISTS public.parameter_memories (
    workspace_id text NOT NULL,
    memory_id text NOT NULL,
    tool_id text NOT NULL,
    tool_version text NOT NULL DEFAULT '',
    parameter_name text NOT NULL,
    value_json jsonb NOT NULL,
    dataset_id text NOT NULL DEFAULT '',
    evidence_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    outcome text NOT NULL DEFAULT 'unknown'
        CHECK (outcome IN ('success', 'failure', 'unknown')),
    conditions_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'invalidated', 'expired')),
    reason text NOT NULL DEFAULT '',
    expires_at timestamptz NULL,
    created_by text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, memory_id)
);

CREATE INDEX IF NOT EXISTS parameter_memories_lookup_idx
    ON public.parameter_memories
        (workspace_id, tool_id, parameter_name, dataset_id, outcome, created_at DESC);

GRANT SELECT, INSERT, UPDATE ON public.parameter_memories TO scipal_core_app;
GRANT SELECT ON public.parameter_memories TO scipal_core_reader;
