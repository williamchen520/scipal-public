/*
# sql_guard: allow-file
Approved additive migration: add corpus_snapshot_id to the single-workspace
tenant copy used when SCIPAL_TENANT_PILOT includes claims.
*/
ALTER TABLE lib_ws_default.claim_card_evidence
  ADD COLUMN IF NOT EXISTS corpus_snapshot_id text;

CREATE INDEX IF NOT EXISTS claim_card_evidence_snapshot_idx
  ON lib_ws_default.claim_card_evidence (corpus_snapshot_id);
