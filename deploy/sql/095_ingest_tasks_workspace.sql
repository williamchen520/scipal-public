-- # sql_guard: allow-file
-- API-22b: ingest task ownership columns.

ALTER TABLE public.ingest_tasks
  ADD COLUMN IF NOT EXISTS requested_by text NOT NULL DEFAULT 'system';
ALTER TABLE public.ingest_tasks
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';

CREATE INDEX IF NOT EXISTS ingest_tasks_workspace_idx
  ON public.ingest_tasks (workspace_id, created_at DESC);
