-- # sql_guard: allow-file
-- Restore the citation projection used by services/papers/citations.py,
-- services/db/read_router.py and services/search/graph_traverser_pg.py.
-- The table originated in the legacy build_db schema and was never part of the
-- canonical corpus schema or migration chain. Idempotent for existing databases.
CREATE TABLE IF NOT EXISTS public.cross_paper_index (
    link_id text PRIMARY KEY,
    source_paper_id text NOT NULL,
    target_paper_id text NOT NULL,
    relation text NOT NULL,
    confidence double precision DEFAULT 1.0
);

CREATE INDEX IF NOT EXISTS idx_cross_paper_index_source
    ON public.cross_paper_index (source_paper_id, relation);
CREATE INDEX IF NOT EXISTS idx_cross_paper_index_target
    ON public.cross_paper_index (target_paper_id, relation);

GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.cross_paper_index TO scipal_corpus_writer;
GRANT SELECT ON public.cross_paper_index TO scipal_corpus_reader;
