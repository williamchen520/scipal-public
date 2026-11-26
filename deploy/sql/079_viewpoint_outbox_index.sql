-- Derived viewpoint index and transactional outbox for approved viewpoints.
CREATE TABLE IF NOT EXISTS lib_ws_default.viewpoint_index (
  viewpoint_id uuid PRIMARY KEY REFERENCES lib_ws_default.viewpoint_entries(viewpoint_id),
  workspace_id text NOT NULL DEFAULT 'ws_default',
  claim_id text NOT NULL,
  title text NOT NULL,
  claim_text text NOT NULL,
  evidence_root_id text NOT NULL,
  evidence_hash text NOT NULL,
  indexed_at timestamptz NOT NULL DEFAULT now(),
  search_vector tsvector GENERATED ALWAYS AS (
    to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(claim_text,''))
  ) STORED
);

CREATE TABLE IF NOT EXISTS lib_ws_default.viewpoint_outbox (
  event_id uuid PRIMARY KEY,
  viewpoint_id uuid NOT NULL UNIQUE REFERENCES lib_ws_default.viewpoint_entries(viewpoint_id),
  workspace_id text NOT NULL DEFAULT 'ws_default',
  event_type text NOT NULL CHECK (event_type IN ('index','archive')),
  status text NOT NULL CHECK (status IN ('queued','running','succeeded','failed','dead')),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  max_attempts integer NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
  lease_until timestamptz NULL,
  worker_id text NULL,
  last_error text NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
