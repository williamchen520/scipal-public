# sql_guard: allow-file
-- E6: time-limited platform support access with dual approval and audit.

CREATE TABLE IF NOT EXISTS public.tenant_support_access (
    grant_id     text PRIMARY KEY,
    tenant_id    text NOT NULL,
    requested_by text NOT NULL,
    reason       text NOT NULL,
    scope        text NOT NULL DEFAULT 'read'
        CHECK (scope IN ('read')),
    status       text NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested','approved','active','expired','revoked','denied')),
    created_at   timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    activated_at timestamptz,
    revoked_at   timestamptz,
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.tenant_support_approvals (
    grant_id    text NOT NULL REFERENCES public.tenant_support_access(grant_id) ON DELETE CASCADE,
    approver_id text NOT NULL,
    decision    text NOT NULL CHECK (decision IN ('approve','deny')),
    reason      text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (grant_id, approver_id)
);

CREATE INDEX IF NOT EXISTS idx_support_access_tenant_status
    ON public.tenant_support_access(tenant_id, status, expires_at);
