-- PERF-05: pagination, protocol list and audit panel indexes.
-- # sql_guard: allow-file (CREATE INDEX only)

CREATE INDEX IF NOT EXISTS protocol_steps_protocol_idx
  ON public.protocol_steps (protocol_id);
CREATE INDEX IF NOT EXISTS protocol_imports_workspace_fetched_idx
  ON public.protocol_imports (workspace_id, fetched_at DESC);
CREATE INDEX IF NOT EXISTS review_events_created_idx
  ON public.review_events (created_at DESC);
CREATE INDEX IF NOT EXISTS adjudications_created_idx
  ON public.adjudications (created_at DESC);
CREATE INDEX IF NOT EXISTS import_sessions_created_idx
  ON public.import_sessions (created_at DESC);
CREATE INDEX IF NOT EXISTS audit_event_created_idx
  ON public.audit_event (created_at DESC);
CREATE INDEX IF NOT EXISTS abstracts_year_idx
  ON public.abstracts (year DESC);
