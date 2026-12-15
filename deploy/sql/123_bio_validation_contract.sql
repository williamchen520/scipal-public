# sql_guard: allow-file
-- K5: bind validation records to the frozen ToolContract identity.

ALTER TABLE public.bio_validation_records
    ADD COLUMN IF NOT EXISTS contract_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS contract_hash text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_bio_validation_contract
    ON public.bio_validation_records (workspace_id, contract_id, tier, status);
