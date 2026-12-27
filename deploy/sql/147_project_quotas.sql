-- # sql_guard: allow-file
-- E9: project-level quota persistence for admission and queue priority.

CREATE TABLE IF NOT EXISTS public.project_quotas (
    project_id text PRIMARY KEY,
    max_queued integer NOT NULL DEFAULT 0,
    max_running integer NOT NULL DEFAULT 0,
    priority integer NOT NULL DEFAULT 5 CHECK (priority BETWEEN 0 AND 9),
    task_type_limits jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_by text NOT NULL DEFAULT '',
    updated_at timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.project_quotas TO scipal_core_app;
GRANT SELECT ON public.project_quotas TO scipal_core_reader;
