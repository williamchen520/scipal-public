ALTER TABLE docs_rag.documents
  ADD COLUMN IF NOT EXISTS source_kind text NOT NULL DEFAULT 'internal_doc',
  ADD COLUMN IF NOT EXISTS tool_id text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS tool_version text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS doc_version text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS source_url text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS source_sha256 text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS license text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_documents_tool
  ON docs_rag.documents (tool_id, tool_version, source_kind);
