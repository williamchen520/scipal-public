# sql_guard: allow-file
-- M3.4: optional failure cause classification for arbitration feedback.

ALTER TABLE arbitration.feedbacks
    ADD COLUMN IF NOT EXISTS cause text NOT NULL DEFAULT ''
    CHECK (cause IN ('', 'evidence_missing', 'independence_violation', 'stale_evidence', 'policy_mismatch', 'other'));
