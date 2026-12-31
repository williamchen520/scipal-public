-- # sql_guard: allow-file
-- M-16: owner scoping for persisted async review/QA tasks.
-- Existing rows keep owner NULL and are treated as legacy/invisible to scoped queries.

ALTER TABLE public.tasks ADD COLUMN IF NOT EXISTS owner text;
ALTER TABLE lib_ws_default.tasks ADD COLUMN IF NOT EXISTS owner text;

CREATE INDEX IF NOT EXISTS idx_tasks_owner_workspace
    ON public.tasks (owner, workspace_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_owner_workspace
    ON lib_ws_default.tasks (owner, workspace_id, status);
