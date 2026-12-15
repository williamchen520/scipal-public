# sql_guard: allow-file
-- E8: tenant quota and non-destructive lifecycle plans.

CREATE TABLE IF NOT EXISTS public.tenant_quotas (
    tenant_id text PRIMARY KEY,
    max_artifact_bytes bigint NOT NULL DEFAULT 0,
    max_artifacts integer NOT NULL DEFAULT 0,
    max_concurrent_runs integer NOT NULL DEFAULT 1,
    updated_by text NOT NULL DEFAULT '',
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.tenant_lifecycle_plans (
    plan_id    text PRIMARY KEY,
    tenant_id  text NOT NULL,
    action     text NOT NULL CHECK (action IN ('delete','migrate')),
    target     text NOT NULL DEFAULT '',
    status     text NOT NULL DEFAULT 'planned'
        CHECK (status IN ('planned','approved','completed','cancelled')),
    reason     text NOT NULL DEFAULT '',
    created_by text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_tenant_lifecycle_plans_tenant
    ON public.tenant_lifecycle_plans(tenant_id, created_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.tenant_quotas TO scipal_core_app;
GRANT SELECT ON public.tenant_quotas TO scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.tenant_lifecycle_plans TO scipal_core_app;
GRANT SELECT ON public.tenant_lifecycle_plans TO scipal_core_reader;
