-- Human-readable note for an artifact revision snapshot.
-- # sql_guard: allow (additive note column on existing artifact_revisions table)
ALTER TABLE artifact_revisions ADD COLUMN IF NOT EXISTS note text NOT NULL DEFAULT '';
