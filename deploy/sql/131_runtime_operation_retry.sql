# sql_guard: allow-file
-- P0.22: distinguish an explicit runtime Operation retry from the initial submit.

ALTER TABLE public.runtime_operations
    ADD COLUMN IF NOT EXISTS retry_count integer NOT NULL DEFAULT 0;
