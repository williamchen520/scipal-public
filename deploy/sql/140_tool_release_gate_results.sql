-- # sql_guard: allow-file (Audit Chain v2 tool release gate results)
-- Persist the five-state gate results evaluated at release approval.

ALTER TABLE public.experiment_tools
  ADD COLUMN IF NOT EXISTS gate_results_json jsonb NOT NULL DEFAULT '[]'::jsonb;
