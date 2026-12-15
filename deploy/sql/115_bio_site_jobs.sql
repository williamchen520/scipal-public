# sql_guard: allow-file
-- B2b: site job queue, leases and per-site runner tokens.

CREATE TABLE IF NOT EXISTS public.site_runner_tokens (
    token_hash    text PRIMARY KEY,
    workspace_id  text NOT NULL,
    site_id       text NOT NULL,
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    revoked_at    timestamptz,
    CONSTRAINT site_runner_tokens_site_fk
        FOREIGN KEY (workspace_id, site_id)
        REFERENCES public.execution_sites (workspace_id, site_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.site_jobs (
    job_id        text PRIMARY KEY,
    workspace_id  text NOT NULL,
    site_id       text NOT NULL,
    status        text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','running','completed','failed','cancelled')),
    attempt       integer NOT NULL DEFAULT 0,
    lease_owner   text NOT NULL DEFAULT '',
    lease_until   timestamptz,
    bundle_json   jsonb NOT NULL,
    result_json   jsonb,
    error_code    text NOT NULL DEFAULT '',
    error_message text NOT NULL DEFAULT '',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    started_at    timestamptz,
    finished_at   timestamptz,
    CONSTRAINT site_jobs_site_fk
        FOREIGN KEY (workspace_id, site_id)
        REFERENCES public.execution_sites (workspace_id, site_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_site_jobs_claim
    ON public.site_jobs(workspace_id, site_id, status, created_at);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.site_runner_tokens TO scipal_core_app;
GRANT SELECT ON public.site_runner_tokens TO scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.site_jobs TO scipal_core_app;
GRANT SELECT ON public.site_jobs TO scipal_core_reader;
