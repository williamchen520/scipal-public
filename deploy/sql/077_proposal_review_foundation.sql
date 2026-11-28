-- Proposal review foundation: batch, draft, immutable proposal, evidence tree,
-- audit, regeneration task, and approved viewpoint entry.
-- Stage 1 only creates schema/constraints/immutability triggers.

CREATE TABLE IF NOT EXISTS lib_ws_default.proposal_batches (
  batch_op_id uuid PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  actor_id text NOT NULL,
  action text NOT NULL CHECK (action IN ('approve', 'reject')),
  request_hash text NOT NULL,
  item_count integer NOT NULL CHECK (item_count > 0 AND item_count <= 100),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lib_ws_default.claim_proposals (
  proposal_id uuid PRIMARY KEY,
  source_draft_id uuid NULL,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  claim_id text NOT NULL,
  root_proposal_id uuid NOT NULL,
  parent_proposal_id uuid NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  version_no integer NOT NULL CHECK (version_no >= 1),
  origin text NOT NULL CHECK (origin IN ('initial', 'manual_revision', 'regeneration')),
  state text NOT NULL CHECK (state IN ('pending_review', 'approved', 'rejected')),
  state_version integer NOT NULL DEFAULT 0 CHECK (state_version >= 0),
  title text NOT NULL,
  claim_text text NOT NULL,
  claim_type text NOT NULL,
  evidence_root_id text NOT NULL,
  evidence_tree jsonb NOT NULL,
  evidence_hash text NOT NULL,
  evidence_source_kind text NOT NULL CHECK (evidence_source_kind IN ('literature', 'code')),
  review_note text NOT NULL DEFAULT '',
  decided_by text NULL,
  decided_at timestamptz NULL,
  approved_viewpoint_id uuid NULL,
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (root_proposal_id, version_no),
  CONSTRAINT claim_proposals_parent_not_self CHECK (parent_proposal_id IS NULL OR parent_proposal_id <> proposal_id),
  CONSTRAINT claim_proposals_approved_has_decision CHECK (state <> 'approved' OR (decided_by IS NOT NULL AND decided_at IS NOT NULL)),
  CONSTRAINT claim_proposals_rejected_has_note CHECK (state <> 'rejected' OR length(btrim(review_note)) > 0)
);

CREATE UNIQUE INDEX IF NOT EXISTS claim_proposals_one_regeneration_child
  ON lib_ws_default.claim_proposals(parent_proposal_id)
  WHERE origin = 'regeneration';
CREATE INDEX IF NOT EXISTS claim_proposals_state_idx
  ON lib_ws_default.claim_proposals(workspace_id, state, updated_at);
CREATE INDEX IF NOT EXISTS claim_proposals_version_idx
  ON lib_ws_default.claim_proposals(claim_id, root_proposal_id, version_no);

CREATE TABLE IF NOT EXISTS lib_ws_default.proposal_drafts (
  draft_id uuid PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  claim_id text NOT NULL,
  root_proposal_id uuid NULL,
  parent_proposal_id uuid NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  origin text NOT NULL CHECK (origin IN ('initial', 'manual_revision', 'regeneration')),
  title text NOT NULL,
  claim_text text NOT NULL,
  claim_type text NOT NULL,
  evidence_root_id text NOT NULL,
  evidence_tree jsonb NOT NULL,
  evidence_hash text NOT NULL,
  evidence_source_kind text NOT NULL CHECK (evidence_source_kind IN ('literature', 'code')),
  state text NOT NULL DEFAULT 'editing' CHECK (state IN ('editing', 'submitted', 'discarded')),
  submitted_proposal_id uuid NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  created_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (submitted_proposal_id)
);

CREATE TABLE IF NOT EXISTS lib_ws_default.proposal_evidence (
  evidence_id uuid PRIMARY KEY,
  proposal_id uuid NOT NULL REFERENCES lib_ws_default.claim_proposals(proposal_id) ON DELETE RESTRICT,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  root_node_id text NOT NULL,
  source_kind text NOT NULL CHECK (source_kind IN ('literature', 'code')),
  document_id text NOT NULL,
  document_version text NULL,
  section_path jsonb NOT NULL DEFAULT '[]'::jsonb,
  anchor jsonb NOT NULL,
  source_marker jsonb NOT NULL DEFAULT '{}'::jsonb,
  tree_json jsonb NOT NULL,
  tree_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (proposal_id, root_node_id)
);

CREATE TABLE IF NOT EXISTS lib_ws_default.proposal_operations (
  operation_id uuid PRIMARY KEY,
  batch_op_id uuid NOT NULL REFERENCES lib_ws_default.proposal_batches(batch_op_id),
  proposal_id uuid NOT NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  action text NOT NULL CHECK (action IN ('approve', 'reject')),
  request_hash text NOT NULL,
  result_status text NOT NULL CHECK (result_status IN ('succeeded', 'blocked')),
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (batch_op_id, proposal_id)
);

CREATE TABLE IF NOT EXISTS lib_ws_default.proposal_audit (
  audit_id uuid PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  batch_op_id uuid NULL,
  task_id uuid NULL,
  proposal_id uuid NOT NULL,
  parent_proposal_id uuid NULL,
  evidence_root_id text NOT NULL,
  action text NOT NULL CHECK (action IN ('submit', 'approve', 'reject', 'regenerate')),
  result text NOT NULL CHECK (result IN ('succeeded', 'blocked')),
  from_state text NULL,
  to_state text NULL,
  reason text NOT NULL DEFAULT '',
  actor_id text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE UNIQUE INDEX IF NOT EXISTS proposal_audit_success_once
  ON lib_ws_default.proposal_audit(batch_op_id, proposal_id, action)
  WHERE result = 'succeeded' AND batch_op_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS lib_ws_default.regeneration_tasks (
  task_id uuid PRIMARY KEY,
  workspace_id text NOT NULL DEFAULT 'ws_default',
  parent_proposal_id uuid NOT NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  batch_op_id uuid NULL,
  status text NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'dead')),
  attempt integer NOT NULL DEFAULT 0 CHECK (attempt >= 0),
  max_attempts integer NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
  lease_until timestamptz NULL,
  worker_id text NULL,
  child_proposal_id uuid NULL REFERENCES lib_ws_default.claim_proposals(proposal_id),
  last_error text NULL,
  evidence_snapshot_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (parent_proposal_id)
);

CREATE TABLE IF NOT EXISTS lib_ws_default.viewpoint_entries (
  viewpoint_id uuid PRIMARY KEY,
  proposal_id uuid NOT NULL UNIQUE REFERENCES lib_ws_default.claim_proposals(proposal_id),
  workspace_id text NOT NULL DEFAULT 'ws_default',
  claim_id text NOT NULL,
  title text NOT NULL,
  claim_text text NOT NULL,
  evidence_root_id text NOT NULL,
  evidence_hash text NOT NULL,
  approved_by text NOT NULL,
  approved_at timestamptz NOT NULL,
  state text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'archived'))
);

-- Immutability: evidence rows and audit rows are append-only.
CREATE OR REPLACE FUNCTION lib_ws_default.reject_row_mutation() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'append-only table: %', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS proposal_evidence_immutable ON lib_ws_default.proposal_evidence;
CREATE TRIGGER proposal_evidence_immutable
  BEFORE UPDATE OR DELETE ON lib_ws_default.proposal_evidence
  FOR EACH ROW EXECUTE FUNCTION lib_ws_default.reject_row_mutation();

DROP TRIGGER IF EXISTS proposal_audit_immutable ON lib_ws_default.proposal_audit;
CREATE TRIGGER proposal_audit_immutable
  BEFORE UPDATE OR DELETE ON lib_ws_default.proposal_audit
  FOR EACH ROW EXECUTE FUNCTION lib_ws_default.reject_row_mutation();

-- Proposal payload is immutable; only review-state fields may move.
CREATE OR REPLACE FUNCTION lib_ws_default.guard_claim_proposal_update() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'claim_proposals rows cannot be deleted';
  END IF;
  IF NEW.proposal_id IS DISTINCT FROM OLD.proposal_id
     OR NEW.source_draft_id IS DISTINCT FROM OLD.source_draft_id
     OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
     OR NEW.claim_id IS DISTINCT FROM OLD.claim_id
     OR NEW.root_proposal_id IS DISTINCT FROM OLD.root_proposal_id
     OR NEW.parent_proposal_id IS DISTINCT FROM OLD.parent_proposal_id
     OR NEW.version_no IS DISTINCT FROM OLD.version_no
     OR NEW.origin IS DISTINCT FROM OLD.origin
     OR NEW.title IS DISTINCT FROM OLD.title
     OR NEW.claim_text IS DISTINCT FROM OLD.claim_text
     OR NEW.claim_type IS DISTINCT FROM OLD.claim_type
     OR NEW.evidence_root_id IS DISTINCT FROM OLD.evidence_root_id
     OR NEW.evidence_tree IS DISTINCT FROM OLD.evidence_tree
     OR NEW.evidence_hash IS DISTINCT FROM OLD.evidence_hash
     OR NEW.evidence_source_kind IS DISTINCT FROM OLD.evidence_source_kind
     OR NEW.created_by IS DISTINCT FROM OLD.created_by
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'claim proposal payload is immutable';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS claim_proposals_payload_immutable ON lib_ws_default.claim_proposals;
CREATE TRIGGER claim_proposals_payload_immutable
  BEFORE UPDATE OR DELETE ON lib_ws_default.claim_proposals
  FOR EACH ROW EXECUTE FUNCTION lib_ws_default.guard_claim_proposal_update();

-- Viewpoint content is immutable; only lifecycle state may change.
CREATE OR REPLACE FUNCTION lib_ws_default.guard_viewpoint_update() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'viewpoint_entries rows cannot be deleted';
  END IF;
  IF NEW.viewpoint_id IS DISTINCT FROM OLD.viewpoint_id
     OR NEW.proposal_id IS DISTINCT FROM OLD.proposal_id
     OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
     OR NEW.claim_id IS DISTINCT FROM OLD.claim_id
     OR NEW.title IS DISTINCT FROM OLD.title
     OR NEW.claim_text IS DISTINCT FROM OLD.claim_text
     OR NEW.evidence_root_id IS DISTINCT FROM OLD.evidence_root_id
     OR NEW.evidence_hash IS DISTINCT FROM OLD.evidence_hash
     OR NEW.approved_by IS DISTINCT FROM OLD.approved_by
     OR NEW.approved_at IS DISTINCT FROM OLD.approved_at THEN
    RAISE EXCEPTION 'viewpoint content is immutable';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS viewpoint_entries_immutable ON lib_ws_default.viewpoint_entries;
CREATE TRIGGER viewpoint_entries_immutable
  BEFORE UPDATE OR DELETE ON lib_ws_default.viewpoint_entries
  FOR EACH ROW EXECUTE FUNCTION lib_ws_default.guard_viewpoint_update();
