-- # sql_guard: allow-file (optional external approval trust root)
-- Store an HMAC signature produced by an external trust-root key.

ALTER TABLE public.human_approvals
  ADD COLUMN IF NOT EXISTS signature text NOT NULL DEFAULT '';
