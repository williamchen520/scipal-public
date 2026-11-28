-- S7-A: single-user hypothesis registry.
-- Additive; no claim/evidence rewrite.

CREATE TABLE IF NOT EXISTS hypotheses (
  hypothesis_id text PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  owner_id text NOT NULL,
  title text NOT NULL,
  lifecycle_status text NOT NULL DEFAULT 'active'
    CHECK (lifecycle_status IN ('active','archived')),
  visibility text NOT NULL DEFAULT 'private'
    CHECK (visibility IN ('private','workspace')),
  current_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hypothesis_versions (
  version_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  version integer NOT NULL,
  statement text NOT NULL,
  rationale text NOT NULL DEFAULT '',
  content_hash text NOT NULL,
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (hypothesis_id, version)
);

CREATE TABLE IF NOT EXISTS hypothesis_claims (
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  claim_id text NOT NULL REFERENCES claim_cards(claim_id),
  relation text NOT NULL CHECK (relation IN ('supports','opposes','neutral')),
  added_by text NOT NULL,
  added_at timestamptz NOT NULL DEFAULT now(),
  note text NOT NULL DEFAULT '',
  PRIMARY KEY (hypothesis_id, claim_id)
);

CREATE TABLE IF NOT EXISTS hypothesis_assessments (
  assessment_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  assessor_id text NOT NULL,
  scope text NOT NULL DEFAULT 'personal'
    CHECK (scope IN ('personal','consensus')),
  status text NOT NULL
    CHECK (status IN ('working_supported','working_refuted','working_inconclusive','parked')),
  rationale text NOT NULL DEFAULT '',
  based_on_version integer NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hypothesis_events (
  event_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  action text NOT NULL,
  actor text NOT NULL,
  note text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS hypotheses_workspace_idx
  ON hypotheses (workspace_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS hypothesis_claims_claim_idx
  ON hypothesis_claims (claim_id);
CREATE INDEX IF NOT EXISTS hypothesis_assessments_hypothesis_idx
  ON hypothesis_assessments (hypothesis_id, created_at DESC);
CREATE INDEX IF NOT EXISTS hypothesis_events_hypothesis_idx
  ON hypothesis_events (hypothesis_id, created_at DESC);
