/*
# sql_guard: allow-file
Working vs formal scope. Default working; existing rows are honestly backfilled
as working because they were never through a formal gate.
*/
ALTER TABLE public.claim_cards
  ADD COLUMN IF NOT EXISTS scope text NOT NULL DEFAULT 'working'
    CHECK (scope IN ('working','formal'));
ALTER TABLE public.claim_cards
  ADD COLUMN IF NOT EXISTS formalized_at timestamptz;
ALTER TABLE public.claim_cards
  ADD COLUMN IF NOT EXISTS formalized_by text;

ALTER TABLE lib_ws_default.claim_cards
  ADD COLUMN IF NOT EXISTS scope text NOT NULL DEFAULT 'working'
    CHECK (scope IN ('working','formal'));
ALTER TABLE lib_ws_default.claim_cards
  ADD COLUMN IF NOT EXISTS formalized_at timestamptz;
ALTER TABLE lib_ws_default.claim_cards
  ADD COLUMN IF NOT EXISTS formalized_by text;

ALTER TABLE artifact_manifest
  ADD COLUMN IF NOT EXISTS scope text NOT NULL DEFAULT 'working'
    CHECK (scope IN ('working','formal'));
ALTER TABLE artifact_manifest
  ADD COLUMN IF NOT EXISTS formalized_at timestamptz;
ALTER TABLE artifact_manifest
  ADD COLUMN IF NOT EXISTS formalized_by text;

CREATE INDEX IF NOT EXISTS claim_cards_scope_idx
  ON public.claim_cards (scope, status);
CREATE INDEX IF NOT EXISTS artifact_manifest_scope_idx
  ON artifact_manifest (scope, state);
