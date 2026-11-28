-- Independent artifact payload store. No cross-database foreign keys.
CREATE TABLE IF NOT EXISTS artifact_payloads (
  artifact_id text PRIMARY KEY,
  content bytea NOT NULL,
  media_type text NOT NULL DEFAULT 'application/octet-stream',
  size_bytes integer NOT NULL,
  sha256 text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS artifact_payloads_sha_idx
  ON artifact_payloads (sha256);
