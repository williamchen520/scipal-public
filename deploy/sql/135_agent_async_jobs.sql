# sql_guard: allow-file
-- P0.12: durable async result inbox for external agent jobs.

ALTER TABLE public.agent_tasks
    DROP CONSTRAINT IF EXISTS agent_tasks_status_check;

ALTER TABLE public.agent_tasks
    ADD CONSTRAINT agent_tasks_status_check
    CHECK (status IN (
        'queued','running','waiting_human','awaiting_result',
        'completed','failed','cancelled'
    ));

CREATE TABLE IF NOT EXISTS public.agent_async_jobs (
  job_id text PRIMARY KEY,
  task_id text NOT NULL REFERENCES public.agent_tasks(task_id) ON DELETE CASCADE,
  agent_id text NOT NULL,
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','completed','failed','cancelled')),
  result_json jsonb,
  error text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz
);

CREATE INDEX IF NOT EXISTS agent_async_jobs_task_idx
    ON public.agent_async_jobs (task_id);
CREATE INDEX IF NOT EXISTS agent_async_jobs_status_idx
    ON public.agent_async_jobs (status, created_at);
