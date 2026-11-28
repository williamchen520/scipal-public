/*
# sql_guard: allow-file
Freeze source claim text hashes at artifact promotion time so a later claim
edit cannot silently change what a published artifact cites.
*/
ALTER TABLE artifact_manifest
  ADD COLUMN IF NOT EXISTS source_claim_hashes jsonb NOT NULL DEFAULT '{}'::jsonb;
