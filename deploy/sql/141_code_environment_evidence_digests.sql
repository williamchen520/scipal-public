-- # sql_guard: allow-file (Audit Chain v2 code/environment/evidence digests)
-- Carry code, environment and evidence digests from proposal to run admission.

ALTER TABLE public.code_derivations
  ADD COLUMN IF NOT EXISTS code_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS environment_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS evidence_digest text NOT NULL DEFAULT '';

ALTER TABLE public.experiment_tools
  ADD COLUMN IF NOT EXISTS code_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS environment_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS evidence_digest text NOT NULL DEFAULT '';
