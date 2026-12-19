-- # sql_guard: allow-file (Audit Chain v2 parameter digests)
-- Store scientific / critical / runtime parameter digests on code derivations.

ALTER TABLE public.code_derivations
  ADD COLUMN IF NOT EXISTS parameter_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS critical_parameter_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS runtime_parameter_digest text NOT NULL DEFAULT '';
