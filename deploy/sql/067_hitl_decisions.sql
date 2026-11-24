-- Append-only HITL decision history.
-- Intentionally no FK cascade: deleting a task must not erase the decision record.

CREATE TABLE IF NOT EXISTS agent_task_decisions (
  decision_id text PRIMARY KEY,
  task_id text NOT NULL,
  decision text NOT NULL CHECK (decision IN ('approve','reject','rerun','dispute')),
  actor text NOT NULL,
  reason text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS agent_task_decisions_task_idx
  ON agent_task_decisions (task_id, created_at DESC);
