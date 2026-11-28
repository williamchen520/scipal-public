-- Revision bytes live with the independent artifact payload store.
CREATE TABLE IF NOT EXISTS artifact_payload_revisions (
  artifact_id text NOT NULL,
  revision integer NOT NULL,
  content bytea NOT NULL,
  sha256 text NOT NULL,
  PRIMARY KEY (artifact_id, revision)
);
GRANT SELECT, INSERT, UPDATE, DELETE ON artifact_payload_revisions TO scipal_artifacts_app;
