# sql_guard: allow-file
-- Runtime operation reconciliation: lookup site job by bundle run idempotency key.

CREATE INDEX IF NOT EXISTS idx_site_jobs_idempotency
    ON public.site_jobs (
        workspace_id,
        (bundle_json -> 'run_request' ->> 'idempotency_key')
    );
