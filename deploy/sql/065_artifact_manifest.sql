-- S10 minimal: artifact manifest and explicit storage-mode policy.
-- Manifest is a pointer catalog, not a unified content store.

CREATE TABLE IF NOT EXISTS artifact_manifest (
  artifact_id text PRIMARY KEY,
  artifact_class text NOT NULL
    CHECK (artifact_class IN ('claim','assessment','code','dataset','other')),
  storage_mode text NOT NULL DEFAULT 'classified'
    CHECK (storage_mode IN ('ephemeral','private','classified')),
  visibility text NOT NULL DEFAULT 'private'
    CHECK (visibility IN ('private','workspace')),
  state text NOT NULL DEFAULT 'draft'
    CHECK (state IN ('draft','accepted','deprecated')),
  retention text NOT NULL DEFAULT 'standard'
    CHECK (retention IN ('ephemeral','standard','permanent')),
  content_hash text NOT NULL,
  storage_ref text NOT NULL DEFAULT '',
  source_claim_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
  source_evidence_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  owner_id text NOT NULL DEFAULT 'local',
  environment_hash text,
  test_status text,
  license text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (storage_mode <> 'ephemeral' OR state = 'draft')
);

CREATE INDEX IF NOT EXISTS artifact_manifest_owner_idx
  ON artifact_manifest (owner_id, created_at DESC);
CREATE INDEX IF NOT EXISTS artifact_manifest_class_idx
  ON artifact_manifest (artifact_class, state, created_at DESC);
