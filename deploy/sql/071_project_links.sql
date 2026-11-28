-- Explicit project links. No inferred associations.
CREATE TABLE IF NOT EXISTS project_claims (
  project_id text NOT NULL,
  claim_id text NOT NULL,
  workspace_id text NOT NULL,
  linked_by text NOT NULL,
  linked_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (project_id, claim_id)
);
CREATE INDEX IF NOT EXISTS project_claims_claim_idx ON project_claims (claim_id);
CREATE INDEX IF NOT EXISTS project_claims_workspace_idx ON project_claims (workspace_id);

CREATE TABLE IF NOT EXISTS project_reviews (
  project_id text NOT NULL,
  review_id text NOT NULL,
  workspace_id text NOT NULL,
  linked_by text NOT NULL,
  linked_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (project_id, review_id)
);
CREATE INDEX IF NOT EXISTS project_reviews_review_idx ON project_reviews (review_id);
CREATE INDEX IF NOT EXISTS project_reviews_workspace_idx ON project_reviews (workspace_id);

CREATE TABLE IF NOT EXISTS project_artifacts (
  project_id text NOT NULL,
  artifact_id text NOT NULL,
  workspace_id text NOT NULL,
  linked_by text NOT NULL,
  linked_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (project_id, artifact_id)
);
CREATE INDEX IF NOT EXISTS project_artifacts_artifact_idx ON project_artifacts (artifact_id);
CREATE INDEX IF NOT EXISTS project_artifacts_workspace_idx ON project_artifacts (workspace_id);
