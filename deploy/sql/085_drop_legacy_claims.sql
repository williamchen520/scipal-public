-- M5c cleanup: drop legacy claim tables after owner-approved backup.
-- Backups:
--   reports/legacy_claims_20261127.dump
--   reports/hypothesis_claims_20261127.dump
-- One orphan hypothesis_claims row pointed at a deleted synthetic claim; it is
-- removed before the FK is repointed to claims.claim_cards.
-- # sql_guard: allow-file
BEGIN;

DELETE FROM public.hypothesis_claims hc
WHERE NOT EXISTS (
  SELECT 1 FROM claims.claim_cards cc WHERE cc.claim_id = hc.claim_id
);

ALTER TABLE public.hypothesis_claims
  DROP CONSTRAINT IF EXISTS hypothesis_claims_claim_id_fkey;

ALTER TABLE public.hypothesis_claims
  ADD CONSTRAINT hypothesis_claims_claim_id_fkey
  FOREIGN KEY (claim_id) REFERENCES claims.claim_cards(claim_id);

DROP TABLE IF EXISTS public.claim_card_events;
DROP TABLE IF EXISTS public.claim_card_evidence;
DROP TABLE IF EXISTS public.claim_cards;

COMMIT;
