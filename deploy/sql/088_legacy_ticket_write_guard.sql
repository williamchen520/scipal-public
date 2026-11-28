-- # sql_guard: allow-file
-- Phase D: legacy claim ticket writes are disabled.
-- Historical claims.claim_card_events ticket:* rows remain readable.
BEGIN;

CREATE OR REPLACE FUNCTION claims.reject_legacy_ticket_event()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.action LIKE 'ticket:%' THEN
        RAISE EXCEPTION 'legacy claim ticket writes are disabled; use arbitration.cases/events';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS reject_legacy_ticket_event ON claims.claim_card_events;

CREATE TRIGGER reject_legacy_ticket_event
BEFORE INSERT OR UPDATE ON claims.claim_card_events
FOR EACH ROW
EXECUTE FUNCTION claims.reject_legacy_ticket_event();

COMMIT;
