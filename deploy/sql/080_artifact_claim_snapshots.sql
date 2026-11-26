-- Freeze source claim projections on the artifact manifest.
-- # sql_guard: allow (add source_claim_snapshots to existing artifact table)
ALTER TABLE public.artifact_manifest
  ADD COLUMN IF NOT EXISTS source_claim_snapshots jsonb NOT NULL DEFAULT '{}'::jsonb;
