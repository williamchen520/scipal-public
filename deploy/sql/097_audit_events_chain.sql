-- # sql_guard: allow-file (LOG-09 audit_events chain migration)
-- LOG-09: append-only audit events with an HMAC chain.
-- # sql_guard: allow (new append-only audit constraint)

ALTER TABLE public.audit_events
  ADD COLUMN IF NOT EXISTS prev_hash text NOT NULL DEFAULT '';
ALTER TABLE public.audit_events
  ADD COLUMN IF NOT EXISTS event_hash text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS audit_events_chain_idx
  ON public.audit_events (workspace_id, created_at, event_id);

CREATE OR REPLACE FUNCTION public.audit_events_block_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  RAISE EXCEPTION 'audit_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS audit_events_no_update ON public.audit_events;
CREATE TRIGGER audit_events_no_update
  BEFORE UPDATE ON public.audit_events
  FOR EACH ROW EXECUTE FUNCTION public.audit_events_block_mutation();

DROP TRIGGER IF EXISTS audit_events_no_delete ON public.audit_events;
CREATE TRIGGER audit_events_no_delete
  BEFORE DELETE ON public.audit_events
  FOR EACH ROW EXECUTE FUNCTION public.audit_events_block_mutation();

REVOKE UPDATE, DELETE ON public.audit_events FROM PUBLIC;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scipal_app') THEN
    EXECUTE 'REVOKE UPDATE, DELETE ON public.audit_events FROM scipal_app';
  END IF;
END;
$$;
