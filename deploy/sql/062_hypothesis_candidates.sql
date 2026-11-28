-- S7-B: hypothesis candidate collection.

CREATE TABLE IF NOT EXISTS hypothesis_queries (
  query_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  query_text text NOT NULL,
  filters_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hypothesis_search_runs (
  run_id text PRIMARY KEY,
  query_id text NOT NULL REFERENCES hypothesis_queries(query_id) ON DELETE CASCADE,
  snapshot_id text,
  result_count integer NOT NULL DEFAULT 0,
  status text NOT NULL CHECK (status IN ('running','completed','failed')),
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz
);

CREATE TABLE IF NOT EXISTS hypothesis_candidates (
  candidate_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  query_id text NOT NULL REFERENCES hypothesis_queries(query_id) ON DELETE CASCADE,
  paper_id text NOT NULL,
  sentence_id text,
  relation_proposed text NOT NULL DEFAULT 'neutral'
    CHECK (relation_proposed IN ('supports','opposes','neutral')),
  source text NOT NULL DEFAULT 'local',
  status text NOT NULL DEFAULT 'proposed'
    CHECK (status IN ('proposed','accepted','rejected','deferred')),
  reviewed_by text,
  reviewed_at timestamptz,
  rationale text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (hypothesis_id, paper_id, sentence_id)
);

CREATE INDEX IF NOT EXISTS hypothesis_queries_hypothesis_idx
  ON hypothesis_queries (hypothesis_id, created_at DESC);
CREATE INDEX IF NOT EXISTS hypothesis_candidates_status_idx
  ON hypothesis_candidates (hypothesis_id, status, created_at DESC);
