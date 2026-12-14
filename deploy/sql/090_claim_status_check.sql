-- # sql_guard: allow-file
-- H6: constrain claim status values and narrow claims write grants.
BEGIN;

ALTER TABLE public.claim_cards
  DROP CONSTRAINT IF EXISTS claim_cards_status_check;
ALTER TABLE public.claim_cards
  ADD CONSTRAINT claim_cards_status_check
  CHECK (status IN ('draft', 'accepted', 'revised', 'rejected', 'contested'));

ALTER TABLE lib_ws_default.claim_cards
  DROP CONSTRAINT IF EXISTS claim_cards_status_check;
ALTER TABLE lib_ws_default.claim_cards
  ADD CONSTRAINT claim_cards_status_check
  CHECK (status IN ('draft', 'accepted', 'revised', 'rejected', 'contested'));

-- 082 granted write on every current and future claims relation. Keep writes
-- limited to the three claim-card views that the application actually writes.
REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA claims FROM scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE
  ON claims.claim_cards, claims.claim_card_evidence, claims.claim_card_events
  TO scipal_core_app;

COMMIT;
