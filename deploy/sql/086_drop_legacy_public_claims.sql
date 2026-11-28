-- M5c cleanup: drop remaining legacy public claim tables.
-- Backup: reports/legacy_public_claims_20261127.dump
-- Keep public.evidence_rows (review) and public.rag_evidence (RAG).
-- # sql_guard: allow-file
BEGIN;

DROP TABLE IF EXISTS public.claim_evidence;
DROP TABLE IF EXISTS public.claims;

COMMIT;
