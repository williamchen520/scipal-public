# sql_guard: allow-file
-- P0.15: unify task/run/plugin correlation across audit and evidence ledgers.

ALTER TABLE public.audit_events
    ADD COLUMN IF NOT EXISTS run_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS plugin_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS correlation_id text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS audit_events_correlation_idx
    ON public.audit_events (workspace_id, correlation_id);

ALTER TABLE public.rag_evidence
    ADD COLUMN IF NOT EXISTS task_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS plugin_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS correlation_id text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS rag_evidence_correlation_idx
    ON public.rag_evidence (correlation_id);
