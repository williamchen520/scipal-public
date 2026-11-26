-- Track the editable child draft produced by a regeneration task.
-- # sql_guard: allow (add child_draft_id and index to existing task table)
ALTER TABLE lib_ws_default.regeneration_tasks
  ADD COLUMN IF NOT EXISTS child_draft_id uuid NULL REFERENCES lib_ws_default.proposal_drafts(draft_id);

CREATE UNIQUE INDEX IF NOT EXISTS regeneration_tasks_child_draft_unique
  ON lib_ws_default.regeneration_tasks(child_draft_id)
  WHERE child_draft_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS proposal_drafts_one_regeneration_draft
  ON lib_ws_default.proposal_drafts(parent_proposal_id)
  WHERE origin = 'regeneration' AND parent_proposal_id IS NOT NULL;
