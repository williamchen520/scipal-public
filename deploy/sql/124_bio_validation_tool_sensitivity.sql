# sql_guard: allow-file
-- K5.2: validation tool identity and L1 sensitivity results.

ALTER TABLE public.bio_validation_records
    ADD COLUMN IF NOT EXISTS tool_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS tool_version text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS sensitivity_json jsonb NOT NULL DEFAULT '[]'::jsonb;

CREATE INDEX IF NOT EXISTS idx_bio_validation_tool
    ON public.bio_validation_records (workspace_id, tool_id, tool_version, tier, status);
