# sql_guard: allow-file
-- P0.19: keep human decisions separate and mark Personal self-approval explicitly.

ALTER TABLE public.agent_task_decisions
    ADD COLUMN IF NOT EXISTS personal_self_approval boolean NOT NULL DEFAULT false;
