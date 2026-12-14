# sql_guard: allow-file
-- P1-1: artifact payloads may live in local/S3 object storage.
ALTER TABLE public.artifact_payloads
    ADD COLUMN IF NOT EXISTS storage_kind text NOT NULL DEFAULT 'postgres';
ALTER TABLE public.artifact_payloads
    ADD COLUMN IF NOT EXISTS object_key text;
ALTER TABLE public.artifact_payloads ALTER COLUMN content DROP NOT NULL;

CREATE INDEX IF NOT EXISTS artifact_payloads_storage_idx
    ON public.artifact_payloads (storage_kind, object_key);
