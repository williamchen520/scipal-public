-- # sql_guard: allow-file
-- P0-2: serialize audit chain appends and reject new empty hash rows.

ALTER TABLE public.audit_events
  ADD COLUMN IF NOT EXISTS chain_seq bigserial;

CREATE UNIQUE INDEX IF NOT EXISTS audit_events_chain_seq_idx
  ON public.audit_events (workspace_id, chain_seq);

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conname = 'audit_events_event_hash_nonempty'
      AND conrelid = 'public.audit_events'::regclass
  ) THEN
    ALTER TABLE public.audit_events
      ADD CONSTRAINT audit_events_event_hash_nonempty
      CHECK (event_hash <> '') NOT VALID;
  END IF;
END;
$$;
