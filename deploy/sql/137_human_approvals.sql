-- # sql_guard: allow-file (Audit Chain v2 human approvals)
-- Object-bound human approvals for high-risk actions.

CREATE TABLE IF NOT EXISTS public.human_approvals (
    approval_id text PRIMARY KEY,
    workspace_id text NOT NULL,
    actor_id text NOT NULL,
    action text NOT NULL,
    target_type text NOT NULL,
    target_id text NOT NULL,
    target_digest text NOT NULL,
    scope text NOT NULL DEFAULT '',
    expires_at timestamptz NOT NULL,
    nonce text NOT NULL,
    single_use boolean NOT NULL DEFAULT true,
    used_at timestamptz NULL,
    state text NOT NULL DEFAULT 'active'
        CHECK (state IN ('active', 'used', 'expired', 'revoked')),
    created_at timestamptz NOT NULL DEFAULT now(),
    audit_event_id text NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS human_approvals_workspace_idx
  ON public.human_approvals (workspace_id, state, expires_at);

GRANT SELECT, INSERT, UPDATE ON public.human_approvals TO scipal_core_app;
GRANT SELECT ON public.human_approvals TO scipal_core_reader;
