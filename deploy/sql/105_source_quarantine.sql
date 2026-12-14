# sql_guard: allow-file
-- Phase 3: quarantine records that fail license / retraction / evidence gates.

CREATE TABLE IF NOT EXISTS public.source_quarantine (
    id bigserial PRIMARY KEY,
    source text NOT NULL,
    source_id text NOT NULL,
    raw_hash text NOT NULL DEFAULT '',
    reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
    record_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    resolved boolean NOT NULL DEFAULT false,
    UNIQUE (source, source_id, raw_hash)
);

CREATE INDEX IF NOT EXISTS idx_source_quarantine_unresolved
    ON public.source_quarantine (resolved, created_at);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scipal_corpus_writer') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE ON public.source_quarantine TO scipal_corpus_writer';
        EXECUTE 'GRANT USAGE, SELECT ON SEQUENCE public.source_quarantine_id_seq TO scipal_corpus_writer';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scipal_corpus_reader') THEN
        EXECUTE 'GRANT SELECT ON public.source_quarantine TO scipal_corpus_reader';
    END IF;
END $$;
