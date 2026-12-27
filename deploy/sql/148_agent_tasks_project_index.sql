-- # sql_guard: allow-file
-- E9: support project-scoped admission/queue counts.

CREATE INDEX IF NOT EXISTS agent_tasks_project_status_type_idx
ON public.agent_tasks ((input_json->>'project_id'), status, type)
WHERE status IN ('queued','running');
