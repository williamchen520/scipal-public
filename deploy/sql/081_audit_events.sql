-- Unified audit envelope (M4a). Existing audit tables remain until M4b.
-- # sql_guard: allow (new append-only audit table)
CREATE TABLE IF NOT EXISTS public.audit_events (
  event_id uuid PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  aggregate_type text NOT NULL,
  aggregate_id text NOT NULL,
  action text NOT NULL,
  result text NOT NULL,
  actor_id text NOT NULL,
  before_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  after_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  reason text NOT NULL DEFAULT '',
  evidence_root_id text NOT NULL DEFAULT '',
  batch_op_id uuid NULL,
  task_id uuid NULL,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_events_aggregate_idx
  ON public.audit_events (aggregate_type, aggregate_id, created_at);
CREATE INDEX IF NOT EXISTS audit_events_batch_idx
  ON public.audit_events (batch_op_id) WHERE batch_op_id IS NOT NULL;
