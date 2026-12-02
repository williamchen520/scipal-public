-- # sql_guard: allow-file
-- A1: idempotency keys for retry-safe POST endpoints.

CREATE TABLE IF NOT EXISTS public.api_idempotency (
  scope text NOT NULL,
  key text NOT NULL,
  request_hash text NOT NULL,
  status text NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress','completed')),
  response_json jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope, key)
);

CREATE INDEX IF NOT EXISTS api_idempotency_created_idx
  ON public.api_idempotency (created_at);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.api_idempotency TO scipal_core_app;
