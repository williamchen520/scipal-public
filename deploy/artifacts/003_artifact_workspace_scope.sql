# sql_guard: allow-file
-- B5: scope artifact payloads and object keys by workspace/tenant.
ALTER TABLE public.artifact_payloads
    ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS artifact_payloads_workspace_idx
    ON public.artifact_payloads (workspace_id);
