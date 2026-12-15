# sql_guard: allow-file
-- K7: mark operational simulation incidents/repairs without polluting readiness.

ALTER TABLE public.bio_execution_incidents
    ADD COLUMN IF NOT EXISTS simulation boolean NOT NULL DEFAULT false;
ALTER TABLE public.bio_repair_records
    ADD COLUMN IF NOT EXISTS simulation boolean NOT NULL DEFAULT false;

CREATE INDEX IF NOT EXISTS idx_bio_incidents_simulation
    ON public.bio_execution_incidents (workspace_id, simulation, status);
