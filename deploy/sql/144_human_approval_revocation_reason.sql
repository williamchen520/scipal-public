-- # sql_guard: allow-file (approval revocation reason audit visibility)
-- Keep the revocation reason on the approval record for the audit report.

ALTER TABLE public.human_approvals
  ADD COLUMN IF NOT EXISTS revocation_reason text NOT NULL DEFAULT '';
