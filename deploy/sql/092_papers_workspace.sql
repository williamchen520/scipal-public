-- # sql_guard: allow-file
-- API-08: papers ownership column. Existing corpus rows are default workspace.

ALTER TABLE public.papers
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';

CREATE INDEX IF NOT EXISTS papers_workspace_id_idx
  ON public.papers (workspace_id);
