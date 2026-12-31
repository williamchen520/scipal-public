-- M-14: server-issued evidence snapshots for /api/verify.
-- Evidence text is stored server-side; callers only pass the opaque set_id.

CREATE TABLE IF NOT EXISTS public.verification_evidence_sets (
    set_id text PRIMARY KEY,
    evidence jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS verification_evidence_sets_created_idx
    ON public.verification_evidence_sets (created_at);

GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.verification_evidence_sets TO scipal_core_app;
