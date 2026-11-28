-- # sql_guard: allow-file
-- M5b2b: move publication-owned tables from public to the publication schema.
-- Rollback: move the six tables back to public with SET SCHEMA.
-- # sql_guard: allow (schema move with explicit grants)
BEGIN;

CREATE SCHEMA IF NOT EXISTS publication;

ALTER TABLE public.artifact_manifest SET SCHEMA publication;
ALTER TABLE public.artifact_revisions SET SCHEMA publication;
ALTER TABLE public.artifact_manifest_events SET SCHEMA publication;
ALTER TABLE lib_ws_default.viewpoint_entries SET SCHEMA publication;
ALTER TABLE lib_ws_default.viewpoint_index SET SCHEMA publication;
ALTER TABLE lib_ws_default.viewpoint_outbox SET SCHEMA publication;

GRANT USAGE ON SCHEMA publication TO scipal_core_app, scipal_core_reader, scipal_artifacts_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA publication TO scipal_core_app;
GRANT SELECT ON ALL TABLES IN SCHEMA publication TO scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA publication TO scipal_artifacts_app;

COMMIT;
