/*
# sql_guard: allow-file
S7-D additive migration: mechanism table + candidate mechanism_id.
*/
CREATE TABLE IF NOT EXISTS hypothesis_mechanisms (
  mechanism_id text PRIMARY KEY,
  hypothesis_id text NOT NULL REFERENCES hypotheses(hypothesis_id) ON DELETE CASCADE,
  label text NOT NULL,
  description text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (hypothesis_id, label)
);

ALTER TABLE hypothesis_candidates
  ADD COLUMN IF NOT EXISTS mechanism_id text
  REFERENCES hypothesis_mechanisms(mechanism_id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS hypothesis_mechanisms_hypothesis_idx
  ON hypothesis_mechanisms (hypothesis_id, created_at);
CREATE INDEX IF NOT EXISTS hypothesis_candidates_mechanism_idx
  ON hypothesis_candidates (mechanism_id, status);
