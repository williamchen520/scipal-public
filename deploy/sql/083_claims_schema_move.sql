-- M5b2a: move claim tables from lib_ws_default to the claims schema.
-- Rollback: move the three claims tables back to lib_ws_default with SET SCHEMA; then recreate views.
-- # sql_guard: allow (schema move with explicit grants)
BEGIN;

DROP VIEW IF EXISTS claims.claim_cards;
DROP VIEW IF EXISTS claims.claim_card_evidence;
DROP VIEW IF EXISTS claims.claim_card_events;

ALTER TABLE lib_ws_default.claim_cards SET SCHEMA claims;
ALTER TABLE lib_ws_default.claim_card_evidence SET SCHEMA claims;
ALTER TABLE lib_ws_default.claim_card_events SET SCHEMA claims;

GRANT USAGE ON SCHEMA claims TO scipal_core_app, scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON claims.claim_cards TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON claims.claim_card_evidence TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON claims.claim_card_events TO scipal_core_app;
GRANT SELECT ON claims.claim_cards TO scipal_core_reader;
GRANT SELECT ON claims.claim_card_evidence TO scipal_core_reader;
GRANT SELECT ON claims.claim_card_events TO scipal_core_reader;

COMMIT;
