-- Artifact manifest audit events (append-only).
CREATE TABLE IF NOT EXISTS artifact_manifest_events (
  event_id text PRIMARY KEY,
  artifact_id text NOT NULL REFERENCES artifact_manifest(artifact_id) ON DELETE CASCADE,
  action text NOT NULL,
  actor text NOT NULL,
  note text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS artifact_manifest_events_artifact_idx
  ON artifact_manifest_events (artifact_id, created_at DESC);
