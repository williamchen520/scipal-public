-- # sql_guard: allow (expand artifact_class CHECK to include claim_signoff)
ALTER TABLE artifact_manifest DROP CONSTRAINT IF EXISTS artifact_manifest_artifact_class_check;
-- # sql_guard: allow (add expanded artifact_class CHECK constraint)
ALTER TABLE artifact_manifest ADD CONSTRAINT artifact_manifest_artifact_class_check
  CHECK (artifact_class IN ('claim', 'claim_signoff', 'assessment', 'code', 'dataset', 'other'));
