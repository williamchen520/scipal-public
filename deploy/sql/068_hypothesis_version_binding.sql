/*
# sql_guard: allow-file
H1 version binding: record which hypothesis version a candidate/claim was
evaluated against. Historical rows stay NULL; no fabricated backfill.
*/
ALTER TABLE hypothesis_candidates
  ADD COLUMN IF NOT EXISTS based_on_version integer;

ALTER TABLE hypothesis_claims
  ADD COLUMN IF NOT EXISTS based_on_version integer;

CREATE INDEX IF NOT EXISTS hypothesis_candidates_version_idx
  ON hypothesis_candidates (hypothesis_id, based_on_version);
CREATE INDEX IF NOT EXISTS hypothesis_claims_version_idx
  ON hypothesis_claims (hypothesis_id, based_on_version);
