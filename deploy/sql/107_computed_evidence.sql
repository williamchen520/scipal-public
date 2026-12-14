# sql_guard: allow-file
-- P0-3: computed evidence on claim_card_evidence.

ALTER TABLE claims.claim_card_evidence
    ALTER COLUMN paper_id DROP NOT NULL;

ALTER TABLE claims.claim_card_evidence
    ADD COLUMN IF NOT EXISTS computed_json jsonb;

CREATE INDEX IF NOT EXISTS idx_claim_card_evidence_source_type
    ON claims.claim_card_evidence (source_type);
