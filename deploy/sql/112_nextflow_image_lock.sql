# sql_guard: allow-file
-- B4: pin container image next to the immutable digest.

ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS container_image text;

ALTER TABLE public.experiment_runs
    ADD COLUMN IF NOT EXISTS container_image text;
