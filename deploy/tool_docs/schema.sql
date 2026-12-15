-- Independent tool_docs RagInstance schema.
-- This database/schema is separate from the literature corpus and from scipal_docs.
-- The table names are intentionally compatible with the shared literature PG
-- paragraph engine; only this instance's config points at them.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS tool_docs;

CREATE TABLE IF NOT EXISTS tool_docs.tool_documents (
    paper_id text PRIMARY KEY,
    filename text NOT NULL DEFAULT '',
    title text,
    abstract text,
    journal text,
    year bigint,
    duplicate_of text,
    tool_id text NOT NULL DEFAULT '',
    tool_version text NOT NULL DEFAULT '',
    doc_version text NOT NULL DEFAULT '',
    source_kind text NOT NULL DEFAULT 'tool_doc',
    source_url text NOT NULL DEFAULT '',
    license text NOT NULL DEFAULT '',
    content_sha256 text NOT NULL DEFAULT '',
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tool_docs.tool_doc_paragraphs (
    para_id text PRIMARY KEY,
    paper_id text NOT NULL,
    section_level1 text,
    section_level2 text,
    section_level3 text,
    text text NOT NULL,
    sequence bigint NOT NULL DEFAULT 0,
    page bigint,
    bbox text,
    search_vector tsvector GENERATED ALWAYS AS (to_tsvector('english', coalesce(text, ''))) STORED
);

CREATE TABLE IF NOT EXISTS tool_docs.tool_doc_paragraph_embeddings (
    para_id text PRIMARY KEY REFERENCES tool_docs.tool_doc_paragraphs(para_id) ON DELETE CASCADE,
    paper_id text NOT NULL,
    embedding vector(768) NOT NULL,
    model text NOT NULL DEFAULT '',
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS tool_doc_paragraphs_paper_idx
    ON tool_docs.tool_doc_paragraphs (paper_id);
CREATE INDEX IF NOT EXISTS tool_doc_paragraphs_fts_idx
    ON tool_docs.tool_doc_paragraphs USING GIN (search_vector);
CREATE INDEX IF NOT EXISTS tool_doc_embeddings_paper_idx
    ON tool_docs.tool_doc_paragraph_embeddings (paper_id);
CREATE INDEX IF NOT EXISTS tool_doc_embeddings_hnsw
    ON tool_docs.tool_doc_paragraph_embeddings USING hnsw (embedding vector_cosine_ops);
