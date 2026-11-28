-- M5b1: expose the claims context through a dedicated schema.
-- Data stays in lib_ws_default until M5b2; views are intentionally updatable.
-- # sql_guard: allow (new schema and compatibility views)
CREATE SCHEMA IF NOT EXISTS claims;

CREATE OR REPLACE VIEW claims.claim_cards AS
  SELECT * FROM lib_ws_default.claim_cards;

CREATE OR REPLACE VIEW claims.claim_card_evidence AS
  SELECT * FROM lib_ws_default.claim_card_evidence;

CREATE OR REPLACE VIEW claims.claim_card_events AS
  SELECT * FROM lib_ws_default.claim_card_events;

GRANT USAGE ON SCHEMA claims TO scipal_core_app, scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA claims TO scipal_core_app;
GRANT SELECT ON ALL TABLES IN SCHEMA claims TO scipal_core_reader;
