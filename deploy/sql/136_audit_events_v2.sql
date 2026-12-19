-- # sql_guard: allow-file (audit chain v2 fields)
-- Audit chain v2: versioned canonical event fields.
-- Existing rows remain event_version=1 and keep their original chain.
-- New rows default to event_version=2 and are hashed with the v2 fields.

ALTER TABLE public.audit_events
  ADD COLUMN IF NOT EXISTS event_version integer NOT NULL DEFAULT 1,
  ADD COLUMN IF NOT EXISTS actor_type text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS auth_method text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS object_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS code_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS patch_hash text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS parameter_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS environment_digest text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS evidence_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
  ADD COLUMN IF NOT EXISTS gate_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS rule_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS gate_status text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS approval_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS approval_scope text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS approval_expires timestamptz NULL,
  ADD COLUMN IF NOT EXISTS checkpoint_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS parent_event_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS policy_version text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS audit_events_approval_idx
  ON public.audit_events (workspace_id, approval_id) WHERE approval_id <> '';
CREATE INDEX IF NOT EXISTS audit_events_gate_idx
  ON public.audit_events (workspace_id, gate_status) WHERE gate_status <> '';
