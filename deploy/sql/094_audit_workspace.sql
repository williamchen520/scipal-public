-- # sql_guard: allow-file
-- API-22a: audit ledger/event ownership columns.

ALTER TABLE public.audit_ledger
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';
ALTER TABLE public.audit_ledger
  ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT 'system';
ALTER TABLE public.audit_event
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';
ALTER TABLE public.audit_event
  ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT 'system';

CREATE INDEX IF NOT EXISTS audit_ledger_workspace_idx
  ON public.audit_ledger (workspace_id, created_at DESC);
CREATE INDEX IF NOT EXISTS audit_event_workspace_idx
  ON public.audit_event (workspace_id, chain_id);
