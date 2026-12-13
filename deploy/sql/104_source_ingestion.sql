# sql_guard: allow-file
-- Phase 1 of multi-source ingestion: immutable raw payloads + provenance.
-- These tables are additive and do not change existing retrieval paths.

CREATE TABLE IF NOT EXISTS public.raw_documents (
    raw_id text PRIMARY KEY,
    source text NOT NULL,
    source_id text NOT NULL,
    content_type text NOT NULL DEFAULT '',
    raw_hash text NOT NULL,
    raw_payload bytea NOT NULL,
    license text NOT NULL DEFAULT '',
    fetched_at timestamptz NOT NULL DEFAULT now(),
    schema_version text NOT NULL DEFAULT '',
    UNIQUE (source, source_id, raw_hash)
);

CREATE INDEX IF NOT EXISTS idx_raw_documents_source_id
    ON public.raw_documents (source, source_id);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scipal_corpus_writer') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE ON public.raw_documents TO scipal_corpus_writer';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scipal_corpus_reader') THEN
        EXECUTE 'GRANT SELECT ON public.raw_documents TO scipal_corpus_reader';
    END IF;
END $$;
