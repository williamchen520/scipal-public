-- # sql_guard: allow-file
-- API-07: sentence ownership column. Existing corpus rows are default workspace.

ALTER TABLE public.sentences
  ADD COLUMN IF NOT EXISTS workspace_id text NOT NULL DEFAULT 'ws_default';

CREATE INDEX IF NOT EXISTS sentences_workspace_id_idx
  ON public.sentences (workspace_id);
