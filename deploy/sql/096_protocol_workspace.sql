-- # sql_guard: allow-file
-- API-22c: protocol ownership columns.

ALTER TABLE public.protocol_imports
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';
ALTER TABLE public.protocol_imports
  ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT 'system';

ALTER TABLE public.protocol_runs
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';
ALTER TABLE public.protocol_runs
  ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT 'system';

ALTER TABLE public.protocol_run_files
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';
ALTER TABLE public.protocol_run_files
  ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT 'system';

CREATE INDEX IF NOT EXISTS protocol_imports_workspace_idx
  ON public.protocol_imports (workspace_id, fetched_at DESC);
CREATE INDEX IF NOT EXISTS protocol_runs_workspace_idx
  ON public.protocol_runs (workspace_id, run_date DESC);
CREATE INDEX IF NOT EXISTS protocol_run_files_workspace_idx
  ON public.protocol_run_files (workspace_id, run_id);
