-- # sql_guard: allow-file (Audit Chain v2 tool release parameter digests)
-- Carry derivation parameter digests onto tool releases for run admission.

ALTER TABLE public.experiment_tools
  ADD COLUMN IF NOT EXISTS parameter_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS critical_parameter_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS runtime_parameter_digest text NOT NULL DEFAULT '';
