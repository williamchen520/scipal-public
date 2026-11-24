-- Artifact content revisions: metadata in core, bytes in scipal_artifacts.
CREATE TABLE IF NOT EXISTS artifact_revisions (
  artifact_id text NOT NULL,
  revision integer NOT NULL,
  content_hash text NOT NULL,
  size_bytes integer NOT NULL,
  media_type text NOT NULL DEFAULT 'application/octet-stream',
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (artifact_id, revision)
);
CREATE INDEX IF NOT EXISTS artifact_revisions_artifact_idx
  ON artifact_revisions (artifact_id, revision DESC);
GRANT SELECT, INSERT, UPDATE, DELETE ON artifact_revisions TO scipal_core_app;
