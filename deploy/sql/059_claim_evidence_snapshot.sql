/*
# sql_guard: allow-file
Approved additive migration: add corpus_snapshot_id to public.claim_card_evidence.
The table is intentionally in the public schema for the single-workspace runtime.
*/
﻿ALTER TABLE public.claim_card_evidence
  ADD COLUMN IF NOT EXISTS corpus_snapshot_id text;

CREATE INDEX IF NOT EXISTS claim_card_evidence_snapshot_idx
  ON public.claim_card_evidence (corpus_snapshot_id);
